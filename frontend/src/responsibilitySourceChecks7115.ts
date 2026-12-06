export type ResponsibilityTask7115<T> = {
  name: string;
  load: () => Promise<T>;
};

export type ResponsibilityResult7115<T> =
  | {
      name: string;
      status: 'fulfilled';
      value: T;
      attempts: number;
    }
  | {
      name: string;
      status: 'rejected';
      attempts: number;
    };

const wait7115 = (milliseconds: number) =>
  new Promise<void>(resolve =>
    setTimeout(resolve, milliseconds)
  );

// This scheduler is restricted to responsibility inventory
// reads. It must never receive an approval or other writer.
export async function checkResponsibilitySources7115<T>(
  tasks: readonly ResponsibilityTask7115<T>[],
  isActive: () => boolean,
  retryable: (error: unknown) => boolean,
  pause: (milliseconds: number) => Promise<void> = wait7115,
  onProgress?: (
    result: ResponsibilityResult7115<T>,
    index: number,
  ) => void,
): Promise<ResponsibilityResult7115<T>[]> {

  const names = new Set<string>();

  for (const task of tasks) {
    if (!task.name || names.has(task.name)) {
      throw new Error('Duplicate responsibility source.');
    }
    names.add(task.name);
  }

  const results: ResponsibilityResult7115<T>[] = [];

  let cursor = 0;

  async function worker() {

    while (isActive()) {

      const index = cursor++;

      if (index >= tasks.length) return;

      const task = tasks[index];

      let attempts = 0;

      while (isActive() && attempts < 2) {

        attempts++;

        try {

          const value = await task.load();

          if (!isActive()) return;

          results[index] = {
            name: task.name,
            status: 'fulfilled',
            value,
            attempts,
          };

        } catch (error) {

          if (!isActive()) return;

          if (attempts === 1 && retryable(error)) {

            await pause(300);

            continue;
          }

          results[index] = {
            name: task.name,
            status: 'rejected',
            attempts,
          };

        }

        // Deliver only settled results. A failed callback must
        // never cause a completed source to be requested again.

        if (isActive() && results[index] !== undefined) {

          onProgress?.(results[index], index);

          break;
        }
      }
    }
  }

  // Bound source concurrency, preserving original
  // inventory order regardless of response order.

  await Promise.all(
    Array.from(
      { length: Math.min(2, tasks.length) },
      () => worker(),
    ),
  );

  return results.filter(result => result !== undefined);
}

// Do not retry an authorization or business validation error.
// Only recognizable transport failures are eligible.
export function responsibilityTransportRetryable7115(
  error: unknown,
): boolean {

  if (error instanceof TypeError) return true;

  if (!(error instanceof Error)) return false;

  return (
    error.name === 'AbortError' ||
    error.name === 'TimeoutError' ||
    /failed to fetch|networkerror|network request failed|load failed/i
      .test(error.message) ||
    /HTTP status:\s*(502|503|504)\b/i
      .test(error.message)
  );
}
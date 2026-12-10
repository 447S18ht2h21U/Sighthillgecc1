import { useRef, useState } from 'react';
import type { PointerEvent } from 'react';

export type SignaturePoint = {
  x: number;
  y: number;
};

export type SignatureStroke = SignaturePoint[];

export type SignatureData = {
  version: 1;
  width: 1000;
  height: 320;
  strokes: SignatureStroke[];
};

type Props = {
  label: string;
  disabled?: boolean;
  onChange: (signature: SignatureData | null) => void;
};

const WIDTH = 1000;
const HEIGHT = 320;
const MAX_STROKES = 64;
const MAX_POINTS = 4096;

function strokeLength(stroke: SignatureStroke): number {
  return stroke.reduce((length, point, index) => {
    if (index === 0) return length;
    const previous = stroke[index - 1];
    return length + Math.hypot(
      point.x - previous.x,
      point.y - previous.y
    );
  }, 0);
}

export function NativeSignaturePad7339({
  label,
  disabled = false,
  onChange,
}: Props) {
  const svg = useRef<SVGSVGElement>(null);
  const activePointer = useRef<number | null>(null);
  const activeStroke = useRef<SignatureStroke>([]);
  const completed = useRef<SignatureStroke[]>([]);

  const [strokes, setStrokes] = useState<SignatureStroke[]>([]);
  const [preview, setPreview] = useState<SignatureStroke>([]);
  const [message, setMessage] = useState('');

  function point(event: PointerEvent<SVGSVGElement>): SignaturePoint {
    const rect = event.currentTarget.getBoundingClientRect();

    return {
      x: Math.round(Math.max(0, Math.min(WIDTH,
        (event.clientX - rect.left) / Math.max(rect.width, 1) * WIDTH
      ))),
      y: Math.round(Math.max(0, Math.min(HEIGHT,
        (event.clientY - rect.top) / Math.max(rect.height, 1) * HEIGHT
      ))),
    };
  }

  function publish(next: SignatureStroke[]) {
    completed.current = next;
    setStrokes(next);

    const length = next.reduce(
      (total, stroke) => total + strokeLength(stroke), 0
    );

    onChange(length >= 20 ? {
      version: 1,
      width: WIDTH,
      height: HEIGHT,
      strokes: next.map(stroke =>
        stroke.map(p => ({ ...p }))
      ),
    } : null);
  }

  function start(event: PointerEvent<SVGSVGElement>) {
    if (disabled || activePointer.current !== null) return;
    if (event.pointerType === 'mouse' && event.button !== 0) return;

    const total = completed.current.reduce(
      (sum, stroke) => sum + stroke.length, 0
    );

    if (completed.current.length >= MAX_STROKES || total >= MAX_POINTS - 1) {
      setMessage('Signature limit reached. Clear and sign again.');
      return;
    }

    event.preventDefault();

    try {
      event.currentTarget.setPointerCapture(event.pointerId);
    } catch {
      setMessage('Unable to start signature. Please try again.');
      return;
    }

    activePointer.current = event.pointerId;
    activeStroke.current = [point(event)];
    setPreview([...activeStroke.current]);
    setMessage('');
    onChange(null);
  }

  function move(event: PointerEvent<SVGSVGElement>) {
    if (activePointer.current !== event.pointerId || disabled) return;

    event.preventDefault();

    const total = completed.current.reduce(
      (sum, stroke) => sum + stroke.length, 0
    );

    if (total + activeStroke.current.length >= MAX_POINTS) return;

    const next = point(event);
    const last = activeStroke.current[activeStroke.current.length - 1];

    if (last && Math.hypot(next.x - last.x, next.y - last.y) < 1) return;

    activeStroke.current.push(next);
    setPreview([...activeStroke.current]);
  }

  function finish(event: PointerEvent<SVGSVGElement>) {
    if (activePointer.current !== event.pointerId) return;

    move(event);

    const stroke = [...activeStroke.current];

    activePointer.current = null;
    activeStroke.current = [];
    setPreview([]);

    if (event.currentTarget.hasPointerCapture(event.pointerId)) {
      event.currentTarget.releasePointerCapture(event.pointerId);
    }

    if (!disabled && strokeLength(stroke) >= 2) {
      publish([...completed.current, stroke]);
    } else {
      publish([...completed.current]);
    }
  }

  function cancel(event: PointerEvent<SVGSVGElement>) {
    if (activePointer.current !== event.pointerId) return;

    activePointer.current = null;
    activeStroke.current = [];
    setPreview([]);
    publish([...completed.current]);
  }

  function clear() {
    const pointer = activePointer.current;

    activePointer.current = null;
    activeStroke.current = [];

    if (pointer !== null && svg.current?.hasPointerCapture(pointer)) {
      svg.current.releasePointerCapture(pointer);
    }

    setPreview([]);
    setMessage('');
    publish([]);
  }

  function draw(stroke: SignatureStroke, index: number) {
    return (
      <polyline
        key={index}
        points={stroke.map(p => `${p.x},${p.y}`).join(' ')}
        fill="none"
        stroke="#142B3B"
        strokeWidth="4"
        strokeLinecap="round"
        strokeLinejoin="round"
      />
    );
  }

  return (
    <section className="native-signature-section">
      <h2>{label}</h2>
      <p>Sign inside the box using your finger or stylus.</p>

      <svg
        ref={svg}
        className="native-signature-pad"
        viewBox="0 0 1000 320"
        preserveAspectRatio="none"
        aria-label={`${label} drawing area`}
        onPointerDown={start}
        onPointerMove={move}
        onPointerUp={finish}
        onPointerCancel={cancel}
        onLostPointerCapture={cancel}
        onContextMenu={event => event.preventDefault()}
      >
        <line
          x1="35"
          y1="270"
          x2="965"
          y2="270"
          stroke="#829DAA"
          strokeWidth="2"
        />
        {strokes.map(draw)}
        {preview.length > 0 && draw(preview, -1)}
      </svg>

      <div className="native-signature-actions">
        <button
          type="button"
          className="native-secondary"
          disabled={disabled}
          onClick={clear}
        >
          Clear signature
        </button>

        <span role="status">
          {strokes.reduce((n, s) => n + strokeLength(s), 0) >= 20
            ? 'Signature captured'
            : 'Signature required'}
        </span>
      </div>

      {message && <p role="alert">{message}</p>}
    </section>
  );
}

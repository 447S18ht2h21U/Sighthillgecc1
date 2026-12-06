type API=<T>(
  path:string,
  method?:string,
  data?:unknown,
)=>Promise<T>;

type ProjectIdentity7119={
  id:string;
  code:string;
  state:string;
};

type ProjectPage7119<T>={
  results:T[];
  next:string|null;
};

// Read only the existing authenticated project inventory.
// Never follow an arbitrary server-provided URL.

export async function loadSalesProjectInventory7119<
  T extends ProjectIdentity7119
>(
  api:API,
  isActive:()=>boolean,
):Promise<T[]|null>{

  const found:T[]=[];
  const seen=new Set<string>();

  for(let page=1;page<=100;page++){

    if(!isActive())return null;

    const result=await api<ProjectPage7119<T>>(
      'projects/?sort=NEWEST&page='+page
    );

    if(!isActive())return null;

    if(
      !result||
      !Array.isArray(result.results)||
      (
        result.next!==null&&
        (
          typeof result.next!=='string'||
          !result.next.trim()
        )
      )
    ){
      throw new Error(
        'The sales project inventory could not be verified.'
      );
    }

    if(result.results.length===0&&result.next!==null){

      throw new Error(
        'The sales project inventory has an incomplete page.'
      );
    }

    for(const project of result.results){

      if(
        !project||
        typeof project.id!=='string'||
        !project.id||
        typeof project.code!=='string'||
        !project.code||
        typeof project.state!=='string'||
        seen.has(project.id)
      ){
        throw new Error(
          'The sales project inventory requires reconciliation.'
        );
      }

      seen.add(project.id);
      found.push(project);
    }

    if(result.next===null){

      return found;
    }
  }

  throw new Error(
    'The project list exceeds the current review limit. Use the existing sales project workspace.'
  );
}
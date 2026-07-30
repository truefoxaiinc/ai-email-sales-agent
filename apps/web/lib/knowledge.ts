const allowedExtensions=new Set(["pdf","docx","txt","md","csv"]);
export function validateKnowledgeFile(name:string,size:number,maxSize=25_000_000):string|null{
  const extension=name.split(".").pop()?.toLowerCase()||"";
  if(!allowedExtensions.has(extension))return "Select a PDF, DOCX, TXT, Markdown, or CSV file.";
  if(size<=0)return "The selected file is empty.";
  if(size>maxSize)return "The file exceeds the 25 MB limit.";
  return null;
}
export function sourceReference(page:number|null,row:number|null,section:string|null):string{
  return [page?`Page ${page}`:row?`Row ${row}`:"Document section",section].filter(Boolean).join(" • ");
}

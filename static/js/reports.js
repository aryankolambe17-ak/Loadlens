document.addEventListener("DOMContentLoaded", () => {
  const download=async(path,body)=>{const response=await fetch(path,{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify(body)});if(!response.ok){const data=await response.json();throw new Error(data.error||"Export failed");}const blob=await response.blob();const url=URL.createObjectURL(blob);const anchor=document.createElement("a");anchor.href=url;anchor.download=response.headers.get("Content-Disposition")?.split("filename=").pop()?.replaceAll("\"","")||"loadlens-export";anchor.click();URL.revokeObjectURL(url);};
  const body=()=>({project_id:Number(document.getElementById("report-project").value),analysis:JSON.parse(document.getElementById("report-analysis").value)});
  const run=async(path,extra={})=>{try{await download(path,{...body(),...extra});document.getElementById("report-error").hidden=true;}catch(error){const element=document.getElementById("report-error");element.hidden=false;element.textContent=error.message;}};
  document.getElementById("generate-report").addEventListener("click",()=>run("/api/reports/generate"));
  document.getElementById("export-csv").addEventListener("click",()=>run("/api/reports/export",{format:"csv",rows:[body().analysis]}));
  document.getElementById("export-xlsx").addEventListener("click",()=>run("/api/reports/export",{format:"xlsx",rows:[body().analysis]}));
});

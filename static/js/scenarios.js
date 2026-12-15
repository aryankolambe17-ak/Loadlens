document.addEventListener("DOMContentLoaded", () => {
  const project=document.getElementById("scenario-project");
  const load=async()=>{if(!project.value)return;const response=await fetch(`/api/scenarios?project_id=${project.value}`);const data=await response.json();if(!response.ok)return;document.getElementById("scenario-list").innerHTML=data.length?data.map((item)=>`<p><strong>${item.name}</strong> · inputs ${JSON.stringify(item.inputs)} · outputs ${JSON.stringify(item.outputs)}</p>`).join(""):"No saved scenarios.";};
  project.addEventListener("change",load);
  document.getElementById("save-scenario").addEventListener("click",async()=>{try{const body={project_id:Number(project.value),name:document.getElementById("scenario-name").value,inputs:JSON.parse(document.getElementById("scenario-inputs").value),outputs:JSON.parse(document.getElementById("scenario-outputs").value)};const response=await fetch("/api/scenarios",{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify(body)});const data=await response.json();if(!response.ok)throw new Error(data.error);document.getElementById("scenario-error").hidden=true;await load();}catch(error){const element=document.getElementById("scenario-error");element.hidden=false;element.textContent=error.message;}});
  load();
});

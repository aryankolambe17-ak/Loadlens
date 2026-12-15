document.addEventListener("DOMContentLoaded", () => {
  document.getElementById("run-optimisation").addEventListener("click", async () => {
    const body={expression:document.getElementById("optimisation-expression").value,variables:["x","y"],initial:{x:Number(document.getElementById("optimisation-x").value),y:Number(document.getElementById("optimisation-y").value)},bounds:{x:[-10,10],y:[-10,10]},constraints:[{type:"inequality",direction:"less_equal",expression:document.getElementById("optimisation-constraint").value}],objective:document.getElementById("optimisation-objective").value,method:document.getElementById("optimisation-method").value};
    const response=await fetch("/api/optimise",{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify(body)});
    const data=await response.json();const error=document.getElementById("optimisation-error");
    if(!response.ok){error.hidden=false;error.textContent=data.error;return;}error.hidden=true;
    document.getElementById("optimisation-result").innerHTML=`<p><strong>Objective value:</strong> ${data.objective_value.toFixed(6)}</p><p><strong>Final values:</strong> [${data.final.map((value)=>value.toFixed(6)).join(", ")}]</p><p><strong>Feasible:</strong> ${data.feasible?"Yes":"No"}</p><p><strong>Solver:</strong> ${data.solver_status} (${data.iterations} iterations)</p><p><strong>Global optimality:</strong> ${data.global_optimality}</p>`;
  });
});

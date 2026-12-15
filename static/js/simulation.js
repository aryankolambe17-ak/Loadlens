document.addEventListener("DOMContentLoaded", () => {
  document.getElementById("run-simulation").addEventListener("click", async () => {
    const baseline={x:Number(document.getElementById("sim-x-base").value),y:Number(document.getElementById("sim-y-base").value)};
    const modified={x:Number(document.getElementById("sim-x-new").value),y:Number(document.getElementById("sim-y-new").value)};
    const response=await fetch("/api/simulate",{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify({expression:document.getElementById("sim-expression").value,variables:["x","y"],baseline,changes:modified})});
    const data=await response.json();const error=document.getElementById("simulation-error");
    if(!response.ok){error.hidden=false;error.textContent=data.error;return;}error.hidden=true;
    document.getElementById("simulation-baseline").textContent=data.baseline_result.toFixed(4);
    document.getElementById("simulation-modified").textContent=data.modified_result.toFixed(4);
    document.getElementById("simulation-change").textContent=data.absolute_change.toFixed(4);
    Plotly.react("simulation-chart",[{x:["Baseline","Modified"],y:[data.baseline_result,data.modified_result],type:"bar",marker:{color:["#9ba9bd","#65d6bd"]}}],{margin:{l:55,r:20,t:20,b:50},paper_bgcolor:"rgba(0,0,0,0)",plot_bgcolor:"rgba(0,0,0,0)",font:{color:"#f3f7fb"},yaxis:{gridcolor:"#273650"}},{responsive:true});
  });
});

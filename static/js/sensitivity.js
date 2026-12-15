document.addEventListener("DOMContentLoaded", () => {
  document.getElementById("run-sensitivity").addEventListener("click", async () => {
    const body={expression:document.getElementById("sensitivity-expression").value,variables:["x","y"],point:{x:Number(document.getElementById("sensitivity-x").value),y:Number(document.getElementById("sensitivity-y").value)},variation:Number(document.getElementById("sensitivity-variation").value),seed:Number(document.getElementById("sensitivity-seed").value),samples:1000};
    const response=await fetch("/api/sensitivity",{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify(body)});
    const data=await response.json();const error=document.getElementById("sensitivity-error");
    if(!response.ok){error.hidden=false;error.textContent=data.error;return;}error.hidden=true;
    document.getElementById("sensitivity-ranking").innerHTML=data.ranking.map((name,index)=>`<p><strong>${index+1}. ${name}</strong>: normalised sensitivity ${data.normalized[name]?.toFixed(4) ?? "not defined"}</p>`).join("");
    document.getElementById("sensitivity-monte-carlo").innerHTML=`<p>Mean ${data.monte_carlo.mean.toFixed(4)} · Standard deviation ${data.monte_carlo.standard_deviation.toFixed(4)}</p><p>95% interval: [${data.monte_carlo.lower_95.toFixed(4)}, ${data.monte_carlo.upper_95.toFixed(4)}]</p><p>${data.interpretation}</p>`;
  });
});

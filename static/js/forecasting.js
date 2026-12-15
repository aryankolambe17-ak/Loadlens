document.addEventListener("DOMContentLoaded", () => {
  document.getElementById("run-forecast").addEventListener("click", async () => {
    const values=document.getElementById("forecast-values").value.split(",").map(Number);
    const body={values,method:document.getElementById("forecast-method").value,horizon:Number(document.getElementById("forecast-horizon").value)};
    const response=await fetch("/api/forecast",{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify(body)});
    const data=await response.json();const error=document.getElementById("forecast-error");
    if(!response.ok){error.hidden=false;error.textContent=data.error;return;}error.hidden=true;
    const historyX=values.map((_,i)=>i+1),futureX=data.forecast.map((_,i)=>values.length+i+1);
    Plotly.react("forecast-chart",[{x:historyX,y:values,type:"scatter",mode:"lines+markers",name:"Observed",line:{color:"#65d6bd"}},{x:futureX,y:data.forecast,type:"scatter",mode:"lines+markers",name:"Forecast",line:{color:"#f5b84b",dash:"dash"}},{x:futureX,y:data.upper_95,type:"scatter",mode:"lines",name:"Upper 95%",line:{color:"#526781",width:1}},{x:futureX,y:data.lower_95,type:"scatter",mode:"lines",name:"Lower 95%",line:{color:"#526781",width:1}}],{margin:{l:55,r:20,t:20,b:50},paper_bgcolor:"rgba(0,0,0,0)",plot_bgcolor:"rgba(0,0,0,0)",font:{color:"#f3f7fb"},xaxis:{title:"Period",gridcolor:"#273650"},yaxis:{gridcolor:"#273650"}},{responsive:true});
    document.getElementById("forecast-summary").innerHTML=`<p><strong>Method:</strong> ${data.method}</p><p><strong>RMSE:</strong> ${data.metrics.rmse.toFixed(4)} · <strong>MAE:</strong> ${data.metrics.mae.toFixed(4)} · <strong>R²:</strong> ${data.metrics.r_squared.toFixed(4)}</p><p>${data.assumptions}</p>`;
  });
});

document.addEventListener("DOMContentLoaded", () => {
  const target = document.getElementById("hero-surface");
  if (!target || !window.Plotly) return;
  const x = [], y = [], z = [];
  for (let i = 0; i <= 30; i += 1) {
    const row = [];
    const xValue = -3 + i * 0.2;
    x.push(xValue);
    for (let j = 0; j <= 30; j += 1) {
      const yValue = -3 + j * 0.2;
      if (i === 0) y.push(yValue);
      row.push(0.25 * (xValue * xValue + yValue * yValue));
    }
    z.push(row);
  }
  Plotly.newPlot(target, [{ x, y, z, type: "surface", colorscale: [[0,"#101929"],[0.5,"#1f5061"],[1,"#65d6bd"]], showscale: false }], {
    margin:{l:0,r:0,t:0,b:0},paper_bgcolor:"rgba(0,0,0,0)",plot_bgcolor:"rgba(0,0,0,0)",
    scene:{xaxis:{title:"x",color:"#8291a5",gridcolor:"#25334a"},yaxis:{title:"y",color:"#8291a5",gridcolor:"#25334a"},zaxis:{title:"f(x,y)",color:"#8291a5",gridcolor:"#25334a"},camera:{eye:{x:1.35,y:-1.35,z:.8}}}
  }, {displayModeBar:false,responsive:true});
});

document.addEventListener("DOMContentLoaded", () => {
  const button = document.getElementById("analyse-model");
  if (!button) return;

  const readInputs = () => {
    const variables = document.getElementById("math-variables").value.split(",").map((item) => item.trim()).filter(Boolean);
    const point = {};
    variables.forEach((name) => {
      const input = document.getElementById(`math-${name}`);
      if (input) point[name] = Number(input.value);
    });
    return {
      expression: document.getElementById("math-expression").value,
      variables,
      point,
    };
  };

  const showError = (message) => {
    const element = document.getElementById("math-error");
    element.hidden = false;
    element.textContent = message;
  };

  const post = async (path, body) => {
    const response = await fetch(path, {
      method: "POST",
      headers: {"Content-Type": "application/json"},
      body: JSON.stringify(body),
    });
    const data = await response.json();
    if (!response.ok) throw new Error(data.error || "Calculation failed");
    return data;
  };

  const renderSurface = async (data) => {
    if (!window.Plotly || data.variables.length !== 2) return;
    const surface = await post("/api/math/surface", {
      expression: data.expression,
      variables: data.variables,
      grid_size: 31,
    });
    const [xName, yName] = surface.variables;
    const {x, y, z} = surface;
    Plotly.react("math-surface", [{x, y, z, type:"surface", colorscale:[[0,"#101929"],[.55,"#285769"],[1,"#65d6bd"]], showscale:false}], {
      margin:{l:0,r:0,t:0,b:0},
      paper_bgcolor:"rgba(0,0,0,0)",
      plot_bgcolor:"rgba(0,0,0,0)",
      scene:{xaxis:{title:xName,color:"#8291a5"},yaxis:{title:yName,color:"#8291a5"},zaxis:{title:"f",color:"#8291a5"}}
    }, {responsive:true, displayModeBar:true});
  };

  button.addEventListener("click", async () => {
    const inputs = readInputs();
    const error = document.getElementById("math-error");
    error.hidden = true;
    button.disabled = true;
    button.textContent = "Calculating...";
    try {
      const [derivatives, gradient, hessian] = await Promise.all([
        post("/api/math/differentiate", inputs),
        post("/api/math/gradient", inputs),
        post("/api/math/hessian", inputs),
      ]);
      document.getElementById("math-result-expression").textContent = derivatives.expression;
      document.getElementById("math-gradient-norm").textContent = gradient.magnitude.toFixed(4);
      document.getElementById("math-derivatives").innerHTML = Object.entries(derivatives.derivatives)
        .map(([name, value]) => `<p><strong>∂f/∂${name}</strong> = ${value}</p>`).join("");
      document.getElementById("math-hessian").innerHTML = `<table><tbody>${hessian.symbolic.map((row) => `<tr>${row.map((value) => `<td>${value}</td>`).join("")}</tr>`).join("")}</tbody></table>`;
      await renderSurface({...inputs, expression: derivatives.expression});
    } catch (err) {
      showError(err.message);
    } finally {
      button.disabled = false;
      button.innerHTML = 'Analyse model <i data-lucide="activity"></i>';
      if (window.lucide) lucide.createIcons();
    }
  });
});

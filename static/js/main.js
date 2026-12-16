const $ = (s, root=document) => root.querySelector(s);
const $$ = (s, root=document) => [...root.querySelectorAll(s)];

function toast(message) {
  const el = $("#toast");
  el.textContent = message;
  el.classList.add("show");
  setTimeout(() => el.classList.remove("show"), 2600);
}

async function api(path, body, method="POST") {
  const response = await fetch(path, {
    method,
    headers: body && !(body instanceof FormData) ? {"Content-Type":"application/json"} : undefined,
    body: body instanceof FormData ? body : (body ? JSON.stringify(body) : undefined)
  });
  const data = await response.json();
  if (!response.ok || data.ok === false) throw new Error(data.error || "Request failed");
  return data;
}

function field(label, name, value="", type="text", options={}) {
  const attrs = `name="${name}" value="${String(value).replace(/"/g,"&quot;")}" ${options.step ? `step="${options.step}"` : ""}`;
  return `<div class="field"><label>${label}</label><input type="${type}" ${attrs} ${options.min !== undefined ? `min="${options.min}"` : ""}></div>`;
}

function select(label, name, value, choices) {
  return `<div class="field"><label>${label}</label><select name="${name}">${choices.map(c => `<option ${c===value?"selected":""}>${c}</option>`).join("")}</select></div>`;
}

function panel(title, content) {
  return `<article class="panel"><div class="panel-header"><div><p class="eyebrow">Workspace</p><h2>${title}</h2></div></div>${content}</article>`;
}

function plotLine(el, x, y, title) {
  if (!window.Plotly) return;
  Plotly.react(el, [{x,y,type:"scatter",mode:"lines",line:{color:"#65D6BD",width:2}}], {
    title:{text:title,font:{color:"#F1F5F9",size:12}},
    paper_bgcolor:"rgba(0,0,0,0)",plot_bgcolor:"rgba(0,0,0,0)",
    margin:{l:45,r:20,t:35,b:40},font:{color:"#94A3B8",size:10},
    xaxis:{gridcolor:"#26364F"},yaxis:{gridcolor:"#26364F"}
  }, {responsive:true,displayModeBar:false});
}

async function plotSymbolicModel(el, expression, modelExpression, variable, title) {
  try {
    const d = await api("/api/math/plot", {expression:modelExpression, variables:[variable], variable, minimum:-10, maximum:10, count:200});
    plotLine(el, d.x, d.y, title);
  } catch (e) {
    el.innerHTML = `<div class="empty-state"><i data-lucide="chart-spline"></i><p>${escapeHTML(e.message)}</p></div>`;
  }
}

function showResult(el, data) {
  el.innerHTML = `<div class="code-output">${Object.entries(data).map(([k,v]) => `<div><span style="color:#94A3B8">${k.replace(/_/g," ")}:</span> <span class="result-value">${Array.isArray(v)||typeof v==="object"?JSON.stringify(v,null,2):v}</span></div>`).join("")}</div>`;
}

document.addEventListener("DOMContentLoaded", () => {
  if (window.lucide) lucide.createIcons();
  const sidebar = $("#sidebar"), shell = $(".app-shell");
  $("#menu-button")?.addEventListener("click", () => {
    if (innerWidth <= 760) sidebar.classList.toggle("mobile-open");
    else { sidebar.classList.toggle("collapsed"); shell.classList.toggle("expanded"); }
  });
  $$(".nav-group>a").forEach(a => {
    if (location.pathname === a.getAttribute("href") || (location.pathname === "/" && a.dataset.nav==="dashboard")) a.classList.add("active");
  });
  const hour = new Date().getHours();
  const period = $("#day-period");
  if (period) period.textContent = hour < 12 ? "morning" : hour < 18 ? "afternoon" : "evening";
  loadDashboard();
  initWorkspace();
  initIndustry();
});

async function loadDashboard() {
  if (!$("#metric-projects")) return;
  try {
    const d = await api("/api/dashboard", null, "GET");
    $("#metric-projects").textContent = d.projects;
    $("#metric-calculations").textContent = d.calculations;
    $("#metric-optimizations").textContent = d.optimizations;
    if (d.industry_distribution.length) {
      const chart = $("#industry-chart");
      Plotly.react(chart, [{labels:d.industry_distribution.map(r=>r.industry),values:d.industry_distribution.map(r=>r.count),type:"pie",hole:.58,marker:{colors:["#65D6BD","#6C9EFF","#F5B84B","#A78BFA","#FB7185"]},textinfo:"percent"}], {
        paper_bgcolor:"rgba(0,0,0,0)",plot_bgcolor:"rgba(0,0,0,0)",margin:{l:20,r:20,t:20,b:20},
        font:{color:"#94A3B8",size:10},showlegend:true,legend:{orientation:"h"}
      }, {responsive:true,displayModeBar:false});
    }
    if (d.recent_projects.length) $("#recent-projects").innerHTML = d.recent_projects.map(p =>
      `<div class="record-row"><strong>${escapeHTML(p.name)}</strong><span>${escapeHTML(p.industry)} · ${escapeHTML(p.model||"General model")}</span><button class="icon-button" onclick="location.href='/projects'"><i data-lucide="arrow-right"></i></button></div>`).join("");
    if (d.recent_calculations.length) $("#recent-calculations").innerHTML = d.recent_calculations.map(r =>
      `<div class="record-row"><strong>${escapeHTML(r.kind)}</strong><span>${escapeHTML(r.output)}</span><span>${escapeHTML(r.input.slice(0,20))}</span></div>`).join("");
    if (window.lucide) lucide.createIcons();
  } catch (e) { toast(e.message); }
}

function escapeHTML(v) { const d=document.createElement("div"); d.textContent=v; return d.innerHTML; }

function renderMath(text) {
  if (window.katex) {
    try { return katex.renderToString(String(text).replace(/\*\*/g,"^").replace(/\*/g,"\\cdot "), {throwOnError:false,displayMode:false}); }
    catch (_) {}
  }
  return escapeHTML(String(text));
}

function parsePointInput(text, declaredVariables, options={}) {
  const raw = text.trim();
  if (!raw) {
    if (options.required) throw new Error("Enter an evaluation point.");
    return undefined;
  }
  const entries = raw.split(",").map(entry => entry.trim().split("="));
  if (entries.some(entry => entry.length !== 2 || !entry[0].trim() || entry[1].trim() === "")) {
    throw new Error("Enter points as comma-separated variable=value pairs.");
  }
  const point = {};
  for (const [rawName, rawValue] of entries) {
    const name=rawName.trim();
    const value=Number(rawValue.trim());
    if (!declaredVariables.includes(name)) throw new Error(`Evaluation variable "${name}" is not declared.`);
    if (!Number.isFinite(value)) throw new Error(`The value for "${name}" must be a finite number.`);
    if (Object.prototype.hasOwnProperty.call(point,name)) throw new Error(`Evaluation variable "${name}" was entered more than once.`);
    point[name]=value;
  }
  if (options.requireAll && declaredVariables.some(name=>!Object.prototype.hasOwnProperty.call(point,name))) {
    throw new Error(`Provide a numeric point for each variable: ${declaredVariables.join(", ")}.`);
  }
  return point;
}

function renderMathMatrix(matrix) {
  if (!Array.isArray(matrix) || !matrix.length || matrix.some(row=>!Array.isArray(row))) {
    throw new Error("The server returned an invalid matrix result.");
  }
  const columns=matrix[0].length;
  if (!columns || matrix.some(row=>row.length!==columns)) throw new Error("The server returned a matrix with inconsistent dimensions.");
  return `<div class="table-wrap"><table class="data-table math-matrix"><tbody>${matrix.map(row=>`<tr>${row.map(value=>`<td>${renderMath(value)}</td>`).join("")}</tr>`).join("")}</tbody></table></div>`;
}

function derivativeResponseMarkup(operation, data, context) {
  const row=(label,value)=>`<div><span>${escapeHTML(label)}</span><strong>${value}</strong></div>`;
  const expression=(label,value)=>row(label,renderMath(value));
  let resultMarkup="";
  let numericalMarkup="";

  if (operation==="gradient") {
    const gradient=data.gradient??data.result?.gradient;
    if (!Array.isArray(gradient)||!gradient.length) throw new Error("The server response did not contain valid gradient components.");
    resultMarkup=expression("Gradient",`[${gradient.join(", ")}]`);
    if (data.gradient_values!==null&&data.gradient_values!==undefined) numericalMarkup=row("Gradient at point",escapeHTML(JSON.stringify(data.gradient_values)));
  } else if (operation==="hessian") {
    const matrix=data.hessian??data.result?.hessian;
    if (!matrix) throw new Error("The server response did not contain a Hessian matrix.");
    resultMarkup=row("Hessian",renderMathMatrix(matrix));
    if (data.eigenvalues!==null&&data.eigenvalues!==undefined) numericalMarkup=row("Eigenvalues",escapeHTML(JSON.stringify(data.eigenvalues)));
    if (data.classification) numericalMarkup+=row("Definiteness",escapeHTML(data.classification));
  } else if (operation==="jacobian") {
    const matrix=data.jacobian??data.result?.jacobian;
    if (!matrix) throw new Error("The server response did not contain a Jacobian matrix.");
    resultMarkup=row("Jacobian",renderMathMatrix(matrix));
    if (data.numerical_matrix!==null&&data.numerical_matrix!==undefined) numericalMarkup=row("Jacobian at point",renderMathMatrix(data.numerical_matrix));
    if (data.determinant!==null&&data.determinant!==undefined) numericalMarkup+=row("Determinant",renderMath(data.determinant));
    if (data.rank!==null&&data.rank!==undefined) numericalMarkup+=row("Rank",escapeHTML(String(data.rank)));
  } else {
    let value;
    if (operation==="numerical") value=data.approximation;
    else value=data.symbolic??data.result?.symbolic??(typeof data.result==="string"?data.result:undefined);
    if (value===undefined||value===null||value==="") throw new Error("The server response did not contain a result for this operation.");
    resultMarkup=expression(operation==="numerical"?"Approximation":"Symbolic result",String(value));
    if (operation!=="numerical"&&data.numerical!==null&&data.numerical!==undefined) {
      numericalMarkup=row("Numerical value",escapeHTML(String(data.numerical)));
    }
  }

  if (data.method) numericalMarkup+=row("Method",escapeHTML(String(data.method)));
  if (operation==="directional"&&data.unit_direction) numericalMarkup+=row("Normalised direction",escapeHTML(JSON.stringify(data.unit_direction)));
  if (operation==="taylor") numericalMarkup+=row("Taylor degree",escapeHTML(String(data.degree)));
  if (operation==="taylor"&&context.point) numericalMarkup+=row("Expansion point",escapeHTML(JSON.stringify(context.point)));

  let original=data.original||data.expression||context.expression;
  if (operation==="jacobian") original=`F(${context.variables.join(", ")}) = [${context.components.join(", ")}]`;
  if (!original) original=`F(${context.variables.join(", ")})`;
  const domainWarning=operation==="logarithmic"
    ? "Logarithmic differentiation uses ln(f), so its derivation requires f > 0 on the domain considered."
    : operation==="implicit" ? "The equation is interpreted as F(x,y) = 0; the result requires F_y ≠ 0."
    : "";
  return `<div class="result-list">
    ${row("Operation",escapeHTML(context.operationLabel))}
    ${expression("Original",original)}
    ${resultMarkup}
    ${numericalMarkup}
  </div>${domainWarning?`<div class="warning" style="margin-top:12px">${domainWarning}</div>`:""}
  ${data.message?`<p class="muted" style="margin-top:10px">${escapeHTML(data.message)}</p>`:""}`;
}

function initWorkspace() {
  const el = $("#workspace-content");
  if (!el) return;
  const page = $(".workspace-page").dataset.page;
  if (page === "derivatives") derivatives(el);
  else if (page === "mathematical-lab") mathematicalLab(el);
  else if (page === "gradient-hessian") gradient(el);
  else if (page === "jacobian") jacobian(el);
  else if (page === "critical-points") critical(el);
  else if (page === "problem-builder") problemBuilder(el);
  else if (page === "data-workspace") dataWorkspace(el);
  else if (page === "optimisation") optimisation(el);
  else if (page === "simulation" || page === "sensitivity") sensitivity(el, page);
  else if (page === "scenarios") scenarios(el);
  else if (page === "forecasting") forecasting(el);
  else if (page === "reports") reports(el);
  else if (page === "projects") projects(el);
  else if (page === "industry-explorer") industryExplorer(el);
  else if (page === "documentation") documentation(el);
  else if (page === "settings") settings(el);
}

function derivatives(el, title="Derivatives") {
  const operations = {
    "Ordinary derivative": "ordinary",
    "Partial derivative": "partial",
    "Higher-order partial": "higher",
    "Gradient": "gradient",
    "Hessian": "hessian",
    "Jacobian": "jacobian",
    "Directional derivative": "directional",
    "Total differential": "total",
    "Numerical differentiation": "numerical",
    "Implicit differentiation": "implicit",
    "Parametric differentiation": "parametric",
    "Logarithmic differentiation": "logarithmic",
    "Taylor approximation": "taylor",
  };
  const inputTemplate = `<form id="derivative-form">
    ${select("Operation","operation","Ordinary derivative",Object.keys(operations))}
    <div id="derivative-fields"></div>
    <div class="field-row"><button class="primary-button" type="submit">Calculate</button><button class="secondary-button" type="button" id="clear-derivative">Clear</button></div>
  </form>
  <div class="quick-list" style="margin-top:12px">
    <button class="secondary-button example-button" type="button" data-expression="sin(x)">sin(x)</button>
    <button class="secondary-button example-button" type="button" data-expression="exp(x)">exp(x)</button>
    <button class="secondary-button example-button" type="button" data-expression="x**2 + 3*x*y + 2*y**2">Multivariable</button>
  </div>`;
  el.innerHTML = panel("Symbolic calculator", inputTemplate) +
    panel("Calculated result", `<div id="derivative-result" class="result-box"><div class="empty-state"><i data-lucide="sigma"></i><p>Enter an expression to begin</p></div></div><div id="derivative-chart" class="chart"></div>`);

  const expressionField = (label="Mathematical expression", value="x**3 + 2*x**2 + 5*x + 7", name="expression") =>
    `<div class="field"><label>${label}</label><textarea name="${name}" required>${value}</textarea></div>`;
  const pointField = (value="x=1,y=1") => field("Evaluation point (variable=value)","point",value);
  const renderFields = () => {
    const operation = operations[$("#derivative-form [name=operation]").value];
    let markup = "";
    if (["ordinary","partial","higher","gradient","hessian","directional","total","numerical","implicit","logarithmic","taylor"].includes(operation)) {
      const defaults = operation === "ordinary" || operation === "logarithmic" || operation === "numerical"
        ? "x**3 + 2*x**2 + 5*x + 7" : "x**2 + 3*x*y + 2*y**2";
      const expressionLabel = operation === "implicit" ? "Implicit equation F(x,y) = 0" : "Mathematical expression";
      markup += expressionField(expressionLabel, defaults);
    }
    if (operation === "jacobian") {
      markup += `<div class="field"><label>Vector components (one per line)</label><textarea name="components" required>x**2 + y\nx*y</textarea></div>`;
    }
    if (operation === "parametric") {
      markup += `<div class="field-row">${field("Parameter","parameter","t")}${field("x(t)","x_expression","t")}${field("y(t)","y_expression","t**2")}</div>`;
    }
    if (["ordinary","partial","logarithmic"].includes(operation)) {
      markup += `<div class="field-row">${field("Variables","variables",operation==="ordinary"||operation==="logarithmic"?"x":"x,y")}${field("Differentiation variable","variable",operation==="ordinary"||operation==="logarithmic"?"x":"x")}</div>`;
    }
    if (operation === "implicit") markup += field("Variables","variables","x,y");
    if (operation === "higher") {
      markup += `<div class="field-row">${field("Variables","variables","x,y")}${field("Derivative sequence (x:1,y:1)","steps_text","x:1,y:1")}</div>`;
    }
    if (["gradient","hessian","jacobian","directional","total","taylor"].includes(operation)) {
      markup += field("Variables","variables","x,y");
    }
    if (["ordinary","partial","higher","gradient","hessian","jacobian","directional","total","implicit","logarithmic","parametric"].includes(operation)) {
      const defaultPoint=operation==="parametric"?"t=1":(["ordinary","logarithmic"].includes(operation)?"x=1":"x=1,y=1");
      markup += pointField(defaultPoint);
    }
    if (operation === "ordinary" || operation === "partial") {
      markup += field("Derivative order","order","1","number",{min:1,max:10});
    }
    if (operation === "implicit") {
      markup += `<div class="field-row">${field("Independent variable","variable","x")}${field("Dependent variable","dependent_variable","y")}</div>`;
    }
    if (operation === "directional") {
      markup += field("Direction vector (comma separated)","direction","1,1");
    }
    if (operation === "numerical") {
      markup += `<div class="field-row">${field("Variables","variables","x")}${field("Differentiation variable","variable","x")}</div>`;
      markup += pointField("x=1");
      markup += `<div class="field-row">${field("Step size","step","0.001","number",{min:0.000000001,step:"any"})}${select("Difference method","method","central",["forward","backward","central"])}</div>`;
    }
    if (operation === "taylor") {
      markup += `<div class="field-row">${pointField("x=1,y=1")}${select("Degree","degree","2",["1","2"])}</div>`;
    }
    $("#derivative-fields").innerHTML = markup;
  };
  renderFields();
  $("#derivative-form [name=operation]").addEventListener("change", renderFields);

  $("#derivative-form").onsubmit = async event => {
    event.preventDefault();
    const form = event.currentTarget;
    const fd = new FormData(form);
    const submit = form.querySelector(".primary-button");
    submit.disabled = true;
    submit.textContent = "Calculating...";
    try {
      const operation = operations[fd.get("operation")];
      const variables = (fd.get("variables") || fd.get("parameter") || "x").split(",").map(v=>v.trim()).filter(Boolean);
      const expression = (fd.get("expression") || "").trim();
      const variable = (fd.get("variable") || variables[0]).trim();
      const order = Number(fd.get("order") || 1);
      const pointText = (fd.get("point") || "").trim();
      const point=parsePointInput(pointText,variables,{
        required:operation==="numerical"||operation==="taylor",
        requireAll:operation==="numerical"||operation==="taylor",
      });
      let endpoint, body;
      if (["ordinary","partial","logarithmic"].includes(operation)) {
        if(!expression) throw new Error("Enter a mathematical expression.");
        if(!variables.includes(variable)) throw new Error("The differentiation variable must be declared.");
        if(!Number.isInteger(order)||order<1||order>10) throw new Error("Derivative order must be an integer from 1 to 10.");
        endpoint=operation==="partial"?"/api/math/partial":"/api/math/differentiate";
        body={expression,variables,variable,order,point,operation};
      } else if(operation==="higher") {
        if(!expression) throw new Error("Enter a mathematical expression.");
        const stepText=(fd.get("steps_text")||"").trim();
        const steps=stepText.split(",").map(item=>{
          const parts=item.trim().split(":");
          if(parts.length>2) return {variable:"",order:NaN};
          return {variable:parts[0]?.trim(),order:parts.length===2?Number(parts[1]):1};
        }).filter(step=>step.variable);
        if(!steps.length||steps.some(step=>!variables.includes(step.variable)||!Number.isInteger(step.order)||step.order<1||step.order>10)) throw new Error("Enter derivative steps such as x:2 or x:1,y:1 using declared variables.");
        endpoint="/api/math/higher-order";body={expression,variables,steps,point};
      } else if(operation==="gradient"||operation==="hessian") {
        if(!expression) throw new Error("Enter a mathematical expression.");
        endpoint=`/api/math/${operation}`;body={expression,variables,point};
      } else if(operation==="jacobian") {
        const components=(fd.get("components")||"").split("\n").map(v=>v.trim()).filter(Boolean);
        if(!components.length) throw new Error("Enter at least one vector component.");
        endpoint="/api/math/jacobian";body={components,variables,point};
      } else if(operation==="directional") {
        if(!expression) throw new Error("Enter a mathematical expression.");
        const direction=(fd.get("direction")||"").split(",").map(v=>Number(v.trim()));
        if(direction.length!==variables.length||direction.some(v=>!Number.isFinite(v))) throw new Error("Direction must have one numeric component per declared variable.");
        endpoint="/api/math/directional-derivative";body={expression,variables,point,direction};
      } else if(operation==="total") {
        if(!expression) throw new Error("Enter a mathematical expression.");
        endpoint="/api/math/total-differential";body={expression,variables,point};
      } else if(operation==="numerical") {
        if(!expression) throw new Error("Enter a mathematical expression.");
        if(!variables.includes(variable)) throw new Error("The differentiation variable must be declared.");
        endpoint="/api/math/numerical-derivative";body={expression,variables,variable,point,step:Number(fd.get("step")),method:fd.get("method")};
      } else if(operation==="implicit") {
        if(!expression) throw new Error("Enter an implicit equation.");
        const dependent=fd.get("dependent_variable").trim();
        if(!variables.includes(variable)||!variables.includes(dependent)||variable===dependent) throw new Error("Independent and dependent variables must be distinct declared variables.");
        endpoint="/api/math/differentiate";body={expression,variables,variable,dependent_variable:dependent,operation:"implicit",point,order:1};
      } else if(operation==="parametric") {
        const parameter=fd.get("parameter").trim();
        const xExpression=fd.get("x_expression").trim(), yExpression=fd.get("y_expression").trim();
        if(!parameter||!xExpression||!yExpression) throw new Error("Enter the parameter and both parametric equations.");
        endpoint="/api/math/differentiate";body={expression:"0",variables:[parameter],variable:parameter,operation:"parametric",parameter,x_expression:xExpression,y_expression:yExpression,point,order:1};
      } else if(operation==="taylor") {
        if(!expression) throw new Error("Enter a mathematical expression.");
        const degree=Number(fd.get("degree"));
        if(![1,2].includes(degree)) throw new Error("Taylor degree must be 1 or 2.");
        endpoint="/api/math/taylor";body={expression,variables,point,degree};
      }

      if(!endpoint||!body) throw new Error("This operation is not configured.");
      const data=await api(endpoint,body);
      $("#derivative-result").innerHTML=derivativeResponseMarkup(operation,data,{
        operationLabel:fd.get("operation"),
        expression,
        variables,
        point,
        components:body.components||[],
      });
      if(["ordinary","partial","logarithmic"].includes(operation)&&variables.length===1) {
        const plottedExpression=data.symbolic;
        if(plottedExpression) await plotSymbolicModel($("#derivative-chart"),expression,plottedExpression,variables[0],"Derivative");
        else if(window.Plotly)Plotly.purge($("#derivative-chart"));
      } else if(window.Plotly) Plotly.purge($("#derivative-chart"));
      toast("Calculation complete");
    } catch(error) {
      $("#derivative-result").innerHTML=`<div class="warning">${escapeHTML(error.message)}</div>`;
    } finally {
      submit.disabled=false;
      submit.textContent="Calculate";
    }
  };
  $("#clear-derivative").addEventListener("click",()=>{
    $("#derivative-form").reset();
    renderFields();
    $("#derivative-result").innerHTML=`<div class="empty-state"><i data-lucide="sigma"></i><p>Enter an expression to begin</p></div>`;
    if(window.Plotly)Plotly.purge($("#derivative-chart"));
    if(window.lucide)lucide.createIcons();
  });
  $$(".example-button").forEach(button=>button.addEventListener("click",()=>{
    const operation=operations[$("#derivative-form [name=operation]").value];
    if(["jacobian","parametric"].includes(operation)) return;
    const input=$("#derivative-fields [name=expression]");
    if(input) input.value=button.dataset.expression;
  }));
  if(window.lucide)lucide.createIcons();
}

function mathematicalLab(el) {
  el.innerHTML = panel("Function analysis", `<form id="lab-form">
    <div class="field"><label>Mathematical expression</label><textarea name="expression" required>x**2 + 3*x*y + 2*y**2</textarea></div>
    <div class="field-row">
      ${select("Operation","operation","Gradient",["Numerical evaluation","Gradient","Hessian","Jacobian","Critical points","Directional derivative","Taylor approximation","Total differential"])}
      ${field("Variables (comma separated)","variables","x,y")}
    </div>
    <div class="field-row">${field("Evaluation point","point","x=1,y=1")}${field("Taylor degree","degree","2","number",{min:1,max:2})}</div>
    <div id="lab-extra"></div>
    <div class="field-row"><button class="primary-button" type="submit">Calculate</button><button class="secondary-button" type="button" id="clear-lab">Clear</button></div>
  </form>
  <div class="quick-list" style="margin-top:12px">
    <button class="secondary-button lab-example" type="button" data-expression="x**2 + y**2">Quadratic minimum</button>
    <button class="secondary-button lab-example" type="button" data-expression="x*y + x**2">Saddle example</button>
  </div>`) +
  panel("Mathematical result", `<div id="lab-result" class="result-box"><div class="empty-state"><i data-lucide="flask-conical"></i><p>Select an operation</p></div></div><div id="lab-chart" class="chart"></div>`);

  const updateLabExtra = () => {
    const operation=$("#lab-form [name=operation]").value;
    const extra=$("#lab-extra");
    extra.innerHTML="";
    if(operation==="Directional derivative") extra.innerHTML=field("Unit direction (comma separated)","direction","1,1");
    if(operation==="Jacobian") extra.innerHTML=`<div class="field"><label>Vector components (one per line)</label><textarea name="components">x**2 + y&#10;x*y</textarea></div>`;
  };
  $("#lab-form [name=operation]").addEventListener("change",updateLabExtra);
  $(".lab-example").addEventListener("click",e=>{$("#lab-form [name=expression]").value=e.currentTarget.dataset.expression});
  $$(".lab-example").slice(1).forEach(b=>b.addEventListener("click",e=>{$("#lab-form [name=expression]").value=e.currentTarget.dataset.expression}));

  $("#lab-form").onsubmit=async e=>{
    e.preventDefault();
    const fd=new FormData(e.target), submit=$("#lab-form .primary-button");
    submit.disabled=true; submit.textContent="Calculating...";
    const variables=fd.get("variables").split(",").map(v=>v.trim()).filter(Boolean);
    const point=Object.fromEntries((fd.get("point")||"").split(",").map(v=>v.trim()).map(v=>v.split("=")).filter(v=>v.length===2));
    const operation=fd.get("operation");
    try {
      let d;
      if(operation==="Gradient") d=await api("/api/math/gradient",{expression:fd.get("expression"),variables,point});
      if(operation==="Hessian") d=await api("/api/math/hessian",{expression:fd.get("expression"),variables,point});
      if(operation==="Jacobian") d=await api("/api/math/jacobian",{components:(fd.get("components")||"").split("\n").map(v=>v.trim()).filter(Boolean),variables,point});
      if(operation==="Critical points") d=await api("/api/math/critical-points",{expression:fd.get("expression"),variables});
      if(operation==="Directional derivative") d=await api("/api/math/directional-derivative",{expression:fd.get("expression"),variables,point,direction:(fd.get("direction")||"").split(",").map(Number)});
      if(operation==="Taylor approximation") d=await api("/api/math/taylor",{expression:fd.get("expression"),variables,point,degree:Number(fd.get("degree"))});
      if(operation==="Total differential") d=await api("/api/math/total-differential",{expression:fd.get("expression"),variables,point});
      if(operation==="Numerical evaluation") d=await api("/api/math/differentiate",{expression:fd.get("expression"),variable:variables[0],variables,order:0,point});
      $("#lab-result").innerHTML=`<div class="result-list">${Object.entries(d).filter(([k])=>["operation","gradient","hessian","jacobian","determinant","rank","symbolic","numerical","eigenvalues","classification","definiteness","stationary_points","unit_direction","degree","point"].includes(k)).map(([k,v])=>`<div><span>${escapeHTML(k.replace(/_/g," "))}</span><strong>${Array.isArray(v)||typeof v==="object"?renderMath(JSON.stringify(v,null,2)):renderMath(v)}</strong></div>`).join("")}</div>${d.message?`<div class="warning" style="margin-top:12px">${escapeHTML(d.message)}</div>`:""}`;
      if(variables.length===2) await plotSurface($("#lab-chart"),fd.get("expression"),variables);
      toast("Mathematical analysis complete");
    } catch(error) { $("#lab-result").innerHTML=`<div class="warning">${escapeHTML(error.message)}</div>`; }
    finally { submit.disabled=false; submit.textContent="Calculate"; }
  };
  $("#clear-lab").addEventListener("click",()=>{
    $("#lab-form").reset(); $("#lab-extra").innerHTML="";
    $("#lab-result").innerHTML=`<div class="empty-state"><i data-lucide="flask-conical"></i><p>Select an operation</p></div>`;
    if(window.Plotly)Plotly.purge($("#lab-chart"));
  });
  if(window.lucide)lucide.createIcons();
}

async function plotSurface(el,expression,variables) {
  try {
    const d=await api("/api/math/surface",{expression,variables,minimum:-5,maximum:5});
    Plotly.react(el,[{x:d.x,y:d.y,z:d.z,type:"surface",colorscale:[[0,"#17243A"],[0.5,"#6C9EFF"],[1,"#65D6BD"]],showscale:false},{z:d.z,type:"contour",contours:{coloring:"heat"} }],{paper_bgcolor:"rgba(0,0,0,0)",plot_bgcolor:"rgba(0,0,0,0)",margin:{l:20,r:20,t:30,b:20},font:{color:"#94A3B8",size:10},scene:{xaxis:{title:variables[0]},yaxis:{title:variables[1]},zaxis:{title:"f"}}},{responsive:true,displayModeBar:false});
  } catch(error) {
    el.innerHTML=`<div class="empty-state"><p>${escapeHTML(error.message)}</p></div>`;
  }
}

function gradient(el) {
  el.innerHTML = panel("Gradient & Hessian", `<form id="gradient-form">
    <div class="field"><label>Scalar function f(x,y)</label><textarea name="expression" required>x**2 + 3*x*y + 2*y**2</textarea></div>
    ${field("Variables","variables","x,y")}
    ${field("Evaluation point","point","x=1,y=1")}
    <button class="primary-button">Analyse function</button>
  </form>`) + panel("Analysis", `<div id="gradient-result" class="result-box"><div class="empty-state"><p>Awaiting analysis</p></div></div><div id="gradient-chart" class="chart"></div>`);
  $("#gradient-form").onsubmit = async e => { e.preventDefault(); const fd=new FormData(e.target); const variables=fd.get("variables").split(",").map(v=>v.trim()); const point=Object.fromEntries(fd.get("point").split(",").map(v=>v.trim()).map(v=>v.split("=")).filter(v=>v.length===2)); try { const d=await api("/api/math/gradient",{expression:fd.get("expression"),variables,point}); showResult($("#gradient-result"),d); toast("Gradient and Hessian calculated"); } catch(e) { $("#gradient-result").innerHTML=`<div class="warning">${escapeHTML(e.message)}</div>`; } };
}

function jacobian(el) {
  el.innerHTML = panel("Vector-valued function", `<form id="jacobian-form">
    <div class="field"><label>Components (one per line)</label><textarea name="components" required>x**2 + y&#10;x*y</textarea></div>
    ${field("Variables","variables","x,y")}
    <button class="primary-button">Calculate Jacobian</button>
  </form>`) + panel("Jacobian result", `<div id="jacobian-result" class="result-box"><div class="empty-state"><p>Awaiting matrix</p></div></div>`);
  $("#jacobian-form").onsubmit = async e => { e.preventDefault(); const fd=new FormData(e.target); const components=fd.get("components").split("\n").map(v=>v.trim()).filter(Boolean); try { const d=await api("/api/math/jacobian",{components,variables:fd.get("variables").split(",").map(v=>v.trim())}); showResult($("#jacobian-result"),d); toast("Jacobian calculated"); } catch(e) { $("#jacobian-result").innerHTML=`<div class="warning">${escapeHTML(e.message)}</div>`; } };
}

function critical(el) {
  el.innerHTML = panel("Critical point analysis", `<form id="critical-form">
    <div class="field"><label>Scalar function</label><textarea name="expression" required>x**2 + y**2</textarea></div>
    ${field("Variables","variables","x,y")}
    <button class="primary-button">Find stationary points</button>
  </form>`) + panel("Classification", `<div id="critical-result" class="result-box"><div class="empty-state"><p>No points analysed</p></div></div>`);
  $("#critical-form").onsubmit = async e => { e.preventDefault(); const fd=new FormData(e.target); try { const d=await api("/api/math/critical-points",{expression:fd.get("expression"),variables:fd.get("variables").split(",").map(v=>v.trim())}); showResult($("#critical-result"),d); toast("Critical points analysed"); } catch(e) { $("#critical-result").innerHTML=`<div class="warning">${escapeHTML(e.message)}</div>`; } };
}

function problemBuilder(el) {
  el.innerHTML = panel("Create project", `<form id="project-form">
    ${field("Project name","name","Production scenario")}
    ${select("Industry","industry","Household",["Household","Small Business","Manufacturing","Logistics","Agriculture"])}
    ${select("Objective","objective","maximize",["maximize","minimize"])}
    ${field("Model name","model","Resource model")}
    <div class="field"><label>Mathematical expression</label><textarea name="expression">x**2 + y**2</textarea></div>
    <button class="primary-button">Save project</button>
  </form>`) + panel("Guided model", `<div class="result-list">
    <div><span>1. Problem definition</span><strong>Define</strong></div><div><span>2. Variables and bounds</span><strong>Configure</strong></div>
    <div><span>3. Constraints</span><strong>Validate</strong></div><div><span>4. Objective</span><strong>Optimise</strong></div>
  </div><div class="warning" style="margin-top:14px">Save creates a database record and preserves the supplied expression.</div>`);
  $("#project-form").onsubmit=async e=>{e.preventDefault();const fd=new FormData(e.target);try{const d=await api("/api/projects",Object.fromEntries(fd));toast(`Project ${d.id} saved`)}catch(e){toast(e.message)}};
}

function dataWorkspace(el) {
  el.innerHTML = panel("Dataset upload", `<form id="dataset-form" enctype="multipart/form-data">
    <div class="field"><label>CSV or XLSX file</label><input type="file" name="file" accept=".csv,.xlsx,.xls" required></div>
    <button class="secondary-button" type="submit">Upload and preview</button>
  </form><p class="muted" style="margin-top:12px">Maximum 10 MB · CSV or Excel only</p>`) +
  panel("Dataset preview", `<div id="dataset-result" class="result-box"><div class="empty-state"><i data-lucide="database"></i><p>No dataset loaded</p></div></div>`);
  $("#dataset-form").onsubmit=async e=>{e.preventDefault();const fd=new FormData(e.target);try{const d=await api("/api/datasets/upload",fd);$("#dataset-result").innerHTML=`<div class="result-list"><div><span>Rows</span><strong>${d.row_count}</strong></div><div><span>Missing values</span><strong>${d.missing_values}</strong></div><div><span>Invalid numeric values</span><strong>${d.invalid_values}</strong></div></div><div class="table-wrap"><table class="data-table"><thead><tr>${d.columns.map(c=>`<th>${escapeHTML(c)}</th>`).join("")}</tr></thead><tbody>${d.preview.map(r=>`<tr>${d.columns.map(c=>`<td>${escapeHTML(String(r[c]??""))}</td>`).join("")}</tr>`).join("")}</tbody></table></div>`;toast("Dataset uploaded");}catch(e){$("#dataset-result").innerHTML=`<div class="warning">${escapeHTML(e.message)}</div>`}};
}

function optimisation(el) {
  el.innerHTML = panel("Optimisation model", `<form id="optim-form">
    <div class="field"><label>Objective expression</label><textarea name="expression" required>x**2 + y**2</textarea></div>
    ${field("Variables","variables","x,y")}
    ${field("Initial values","initial","1,1")}
    ${select("Method","method","gradient",["gradient","derivative_free"])}
    <button class="primary-button">Run optimiser</button>
  </form>`) + panel("Solver report", `<div id="optim-result" class="result-box"><div class="empty-state"><p>Awaiting optimisation</p></div></div>`);
  $("#optim-form").onsubmit=async e=>{e.preventDefault();const fd=new FormData(e.target);const variables=fd.get("variables").split(",").map(v=>v.trim());const initial=fd.get("initial").split(",").map(Number);try{const d=await api("/api/optimise",{expression:fd.get("expression"),variables,initial,method:fd.get("method")});showResult($("#optim-result"),d);toast("Optimisation complete")}catch(e){$("#optim-result").innerHTML=`<div class="warning">${escapeHTML(e.message)}</div>`}};
}

function sensitivity(el, page) {
  el.innerHTML = panel(page==="simulation"?"Live simulation":"Sensitivity analysis", `<form id="sensitivity-form">
    <div class="field"><label>Model expression</label><textarea name="expression" required>x**2 + 3*x*y + y**2</textarea></div>
    ${field("Variables","variables","x,y")}
    ${field("Evaluation point","point","x=1,y=1")}
    ${field("Variation (%)","variation","10","number",{step:"1",min:"0"})}
    <button class="primary-button">${page==="simulation"?"Update simulation":"Run sensitivity"}</button>
  </form>`) + panel("Model output", `<div id="sensitivity-result" class="result-box"><div class="empty-state"><p>Adjust inputs to calculate</p></div></div><div id="sensitivity-chart" class="chart"></div>`);
  const run=async()=>{const fd=new FormData($("#sensitivity-form"));const variables=fd.get("variables").split(",").map(v=>v.trim());const point=Object.fromEntries(fd.get("point").split(",").map(v=>v.trim()).map(v=>v.split("=")).filter(v=>v.length===2));try{const d=await api("/api/sensitivity",{expression:fd.get("expression"),variables,point,variation:Number(fd.get("variation"))});showResult($("#sensitivity-result"),d);if(d.sensitivity.length)plotLine($("#sensitivity-chart"),d.sensitivity.map(r=>r.variable),d.sensitivity.map(r=>r.normalized),"Normalised sensitivity");toast("Sensitivity calculated")}catch(e){$("#sensitivity-result").innerHTML=`<div class="warning">${escapeHTML(e.message)}</div>`}};
  $("#sensitivity-form").onsubmit=e=>{e.preventDefault();run()};
  $$("input,select,textarea","#sensitivity-form").forEach(i=>i.addEventListener("change",run));
}

function scenarios(el) {
  el.innerHTML=panel("Scenario comparison",`<form id="scenario-form"><div class="field"><label>Scenario rows (name=value)</label><textarea name="rows">Baseline=100
Efficient=125
Conservative=75</textarea></div><button class="primary-button">Compare scenarios</button></form>`) + panel("Comparison table",`<div id="scenario-result" class="result-box"><div class="empty-state"><p>No scenarios compared</p></div></div><div id="scenario-chart" class="chart"></div>`);
  $("#scenario-form").onsubmit=async e=>{e.preventDefault();const rows=new FormData(e.target).get("rows").split("\n").map(v=>v.split("=")).filter(v=>v.length===2);const scenarios=rows.map(v=>({name:v[0].trim(),objective:Number(v[1]),inputs:{objective:Number(v[1])},feasible:true}));try{const d=await api("/api/scenarios",{scenarios});showResult($("#scenario-result"),d);plotLine($("#scenario-chart"),scenarios.map(s=>s.name),scenarios.map(s=>s.objective),"Scenario objectives");toast("Scenarios compared")}catch(e){$("#scenario-result").innerHTML=`<div class="warning">${escapeHTML(e.message)}</div>`}};
}

function forecasting(el) {
  el.innerHTML=panel("Linear forecast",`<form id="forecast-form"><div class="field"><label>Historical values (comma separated)</label><textarea name="values">120,124,129,127,135,142</textarea></div>${field("Forecast periods","periods","3","number",{min:"1"})}<button class="primary-button">Generate forecast</button></form>`) + panel("Forecast result",`<div id="forecast-result" class="result-box"><div class="empty-state"><p>Awaiting data</p></div></div><div id="forecast-chart" class="chart"></div>`);
  $("#forecast-form").onsubmit=async e=>{e.preventDefault();const fd=new FormData(e.target);const values=fd.get("values").split(",").map(Number);try{const d=await api("/api/forecast",{values,periods:Number(fd.get("periods"))});showResult($("#forecast-result"),d);plotLine($("#forecast-chart"),[...Array(d.fitted.length+d.forecast.length).keys()],values.concat(d.forecast),"Forecast versus projection");toast("Forecast generated")}catch(e){$("#forecast-result").innerHTML=`<div class="warning">${escapeHTML(e.message)}</div>`}};
}

function reports(el) {
  el.innerHTML=panel("Generate PDF report",`<form id="report-form">${field("Project name","project","LOADLENS Analysis")}${field("Industry","industry","General")}<div class="field"><label>Problem statement</label><textarea name="problem">Decision-support analysis</textarea></div>${field("Mathematical model","model","User-supplied model")}<button class="primary-button">Download PDF</button></form>`) + panel("Export formats",`<div class="result-list"><div><span>PDF report</span><strong>Available</strong></div><div><span>CSV export</span><strong>API supported</strong></div><div><span>Excel export</span><strong>Library available</strong></div></div>`);
  $("#report-form").onsubmit=async e=>{e.preventDefault();const fd=new FormData(e.target);const body=Object.fromEntries(fd);const res=await fetch("/api/reports/pdf",{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify(body)});if(!res.ok){toast("Could not generate report");return}const blob=await res.blob();const url=URL.createObjectURL(blob);const a=document.createElement("a");a.href=url;a.download="loadlens-report.pdf";a.click();URL.revokeObjectURL(url);toast("PDF report downloaded")};
}

async function projects(el) {
  el.innerHTML=panel("Saved projects",`<div id="project-list" class="table-list"><div class="empty-row">Loading projects</div></div>`)+panel("Project actions",`<a class="primary-button" href="/problem-builder" style="text-decoration:none">Create new project</a><button class="secondary-button" id="refresh-projects" style="margin-top:10px">Refresh library</button>`);
  const load=async()=>{try{const d=await api("/api/projects",null,"GET");$("#project-list").innerHTML=d.projects.length?d.projects.map(p=>`<div class="record-row"><strong>${escapeHTML(p.name)}</strong><span>${escapeHTML(p.industry)} · ${escapeHTML(p.model||"General model")}</span><button class="icon-button" data-delete="${p.id}" title="Delete project"><i data-lucide="trash-2"></i></button></div>`).join(""):`<div class="empty-row">No saved projects</div>`;$$("[data-delete]").forEach(b=>b.onclick=async()=>{if(!confirm("Delete this project?"))return;await api(`/api/projects/${b.dataset.delete}`,null,"DELETE");load();toast("Project deleted")});if(window.lucide)lucide.createIcons()}catch(e){$("#project-list").innerHTML=`<div class="warning">${escapeHTML(e.message)}</div>`}};$("#refresh-projects").onclick=load;load();
}

function industryExplorer(el) {
  el.innerHTML=panel("Industry domains",`<div class="industry-strip" style="grid-template-columns:1fr 1fr">
    <a href="/industry/household"><i data-lucide="house"></i><span>Household &amp; resources</span></a><a href="/industry/business"><i data-lucide="store"></i><span>Small business</span></a>
    <a href="/industry/manufacturing"><i data-lucide="factory"></i><span>Manufacturing</span></a><a href="/industry/logistics"><i data-lucide="truck"></i><span>Logistics</span></a>
    <a href="/industry/agriculture"><i data-lucide="wheat"></i><span>Agriculture</span></a>
  </div>`) + panel("Shared engine",`<div class="result-list"><div><span>Symbolic parser</span><strong>SymPy</strong></div><div><span>Optimisation</span><strong>SciPy</strong></div><div><span>Data storage</span><strong>SQLite</strong></div><div><span>Visualisation</span><strong>Plotly</strong></div></div>`);
  if(window.lucide)lucide.createIcons();
}

function documentation(el) {
  el.innerHTML=panel("LOADLENS documentation",`<div class="result-list">
    <div><span>Safe expressions</span><strong>Variables and allowlisted functions</strong></div>
    <div><span>Derivatives</span><strong>Symbolic via SymPy</strong></div>
    <div><span>Optimisation</span><strong>SciPy SLSQP or derivative-free methods</strong></div>
    <div><span>Reports</span><strong>PDF via ReportLab</strong></div>
  </div><p class="muted" style="line-height:1.8;margin-top:14px">Results are reproducible calculations based on supplied inputs. Agricultural and sensitivity outputs are model-dependent estimates, not universal measurements.</p>`);
}

function settings(el) {
  el.innerHTML=panel("Workspace settings",`<form><div class="field"><label>Workspace name</label><input value="LOADLENS Local Workspace"></div>${select("Default number format","format","Decimal",["Decimal","Scientific"])}<button type="button" class="primary-button" onclick="toast('Workspace preferences applied locally')">Save preferences</button></form>`) +
  panel("Privacy",`<div class="warning">Data is stored locally in SQLite. Uploaded datasets remain in the uploads directory until managed by the administrator.</div>`);
}

function initIndustry() {
  const el=$("#industry-content"); if(!el)return;
  const industry=$(".workspace-page").dataset.industry;
  if(industry==="household")household(el);
  if(industry==="business")business(el);
  if(industry==="manufacturing")manufacturing(el);
  if(industry==="logistics")logistics(el);
  if(industry==="agriculture")agriculture(el);
}

function household(el) {
  el.innerHTML=panel("Submodule",`<div class="industry-strip" style="grid-template-columns:1fr 1fr 1fr">
    <button class="secondary-button" data-mode="electricity">Electricity</button><button class="secondary-button" data-mode="water">Water</button><button class="secondary-button" data-mode="solar">Solar</button>
  </div><div id="household-form" style="margin-top:14px"></div>`) + panel("Calculated output",`<div id="household-result" class="result-box"><div class="empty-state"><p>Select a submodule</p></div></div><div id="household-chart" class="chart"></div>`);
  const bindRun=(mode)=>{
    $("#household-run").onsubmit=async e=>{
      e.preventDefault(); const fd=new FormData(e.target);
      try{
        let d;
        if(mode==="electricity"){
          const appliances=fd.get("appliances").split("\n").map(line=>{const[name,watts,quantity,hours,days]=line.split(",").map(v=>v.trim());return{name,watts:Number(watts),quantity:Number(quantity),hours:Number(hours),days:Number(days)}});
          d=await api("/api/industries/electricity",{appliances,tariff:Number(fd.get("tariff")),additional_charges:Number(fd.get("additional"))});
          plotLine($("#household-chart"),d.appliances.map(r=>r.name),d.appliances.map(r=>r.kwh),"Appliance consumption");
        }
        if(mode==="water") d=await api("/api/industries/water",{demand:Number(fd.get("demand")),supply:Number(fd.get("supply")),storage:Number(fd.get("storage")),cost:Number(fd.get("cost"))});
        if(mode==="solar") d=await api("/api/industries/solar",{capacity:Number(fd.get("capacity")),generation:Number(fd.get("generation")),consumption:Number(fd.get("consumption")),tariff:Number(fd.get("tariff")),self_consumption:Number(fd.get("self_consumption")),installation_cost:Number(fd.get("installation_cost"))});
        showResult($("#household-result"),d);toast("Household calculation complete");
      }catch(e){$("#household-result").innerHTML=`<div class="warning">${escapeHTML(e.message)}</div>`}
    };
  };
  const load=(mode)=>{
    if(mode==="electricity")$("#household-form").innerHTML=`<form id="household-run"><div class="field"><label>Appliance entries (name,watts,quantity,hours,days)</label><textarea name="appliances">Refrigerator,150,1,24,30
Air conditioner,1200,1,6,30
LED lights,12,8,5,30</textarea></div>${field("Tariff per kWh","tariff","8","number",{step:"0.01"})}${field("Additional charges","additional","0","number",{step:"0.01"})}<button class="primary-button">Calculate bill</button></form>`;
    if(mode==="water")$("#household-form").innerHTML=`<form id="household-run">${field("Daily demand","demand","500","number",{step:"1"})}${field("Available supply","supply","600","number",{step:"1"})}${field("Storage","storage","100","number",{step:"1"})}${field("Cost per unit","cost","0.02","number",{step:"0.001"})}<button class="primary-button">Calculate balance</button></form>`;
    if(mode==="solar")$("#household-form").innerHTML=`<form id="household-run">${field("Panel capacity (kW)","capacity","5","number",{step:"0.1"})}${field("Estimated generation (kWh)","generation","600","number",{step:"1"})}${field("Household consumption","consumption","500","number",{step:"1"})}${field("Tariff","tariff","8","number",{step:"0.01"})}${field("Self-consumption (%)","self_consumption","70","number",{step:"1"})}${field("Installation cost","installation_cost","300000","number",{step:"1"})}<button class="primary-button">Analyse solar</button></form>`;
    bindRun(mode);
  };
  $$("[data-mode]").forEach(b=>b.onclick=()=>{load(b.dataset.mode);$("#household-run").onsubmit=async e=>{e.preventDefault();const fd=new FormData(e.target);try{let d;if(b.dataset.mode==="electricity"){const appliances=fd.get("appliances").split("\n").map(line=>{const [name,watts,quantity,hours,days]=line.split(",").map(v=>v.trim());return{name,watts:Number(watts),quantity:Number(quantity),hours:Number(hours),days:Number(days)}});d=await api("/api/industries/electricity",{appliances,tariff:Number(fd.get("tariff")),additional_charges:Number(fd.get("additional"))});plotLine($("#household-chart"),d.appliances.map(r=>r.name),d.appliances.map(r=>r.kwh),"Appliance consumption")}if(b.dataset.mode==="water")d=await api("/api/industries/water",{demand:Number(fd.get("demand")),supply:Number(fd.get("supply")),storage:Number(fd.get("storage")),cost:Number(fd.get("cost"))});if(b.dataset.mode==="solar")d=await api("/api/industries/solar",{capacity:Number(fd.get("capacity")),generation:Number(fd.get("generation")),consumption:Number(fd.get("consumption")),tariff:Number(fd.get("tariff")),self_consumption:Number(fd.get("self_consumption")),installation_cost:Number(fd.get("installation_cost"))});showResult($("#household-result"),d);toast("Household calculation complete")}catch(e){$("#household-result").innerHTML=`<div class="warning">${escapeHTML(e.message)}</div>`}}});
  load("electricity");
}

function business(el) {
  el.innerHTML=panel("Business inputs",`<form id="business-form"><div class="field"><label>Products (name,price,quantity,variable cost)</label><textarea name="products">Standard,50,100,30
Premium,80,60,45</textarea></div>${field("Fixed cost","fixed","1000","number",{step:"0.01"})}<button class="primary-button">Calculate profit</button></form>`) + panel("Profit report",`<div id="business-result" class="result-box"><div class="empty-state"><p>Awaiting calculation</p></div></div><div id="business-chart" class="chart"></div>`);
  $("#business-form").onsubmit=async e=>{e.preventDefault();const fd=new FormData(e.target);const products=fd.get("products").split("\n").map(line=>{const[name,price,quantity,variable_cost]=line.split(",").map(v=>v.trim());return{name,price:Number(price),quantity:Number(quantity),variable_cost:Number(variable_cost)}});try{const d=await api("/api/industries/business",{products,fixed_cost:Number(fd.get("fixed"))});showResult($("#business-result"),d);plotLine($("#business-chart"),d.products.map(p=>p.name),d.products.map(p=>p.profit),"Product profit");toast("Business analysis complete")}catch(e){$("#business-result").innerHTML=`<div class="warning">${escapeHTML(e.message)}</div>`}};
}

function manufacturing(el) {
  el.innerHTML=panel("Production inputs",`<form id="manufacturing-form">${field("Quantity","quantity","100","number",{step:"1"})}${field("Material per unit","material_per_unit","2","number",{step:"0.01"})}${field("Material price","material_price","5","number",{step:"0.01"})}${field("Labour cost","labour_cost","300","number",{step:"0.01"})}${field("Machine cost","machine_cost","500","number",{step:"0.01"})}${field("Available material","available_material","300","number",{step:"0.01"})}${field("Machine capacity","machine_capacity","120","number",{step:"1"})}${field("Waste assumption (%)","waste_rate","3","number",{step:"0.1"})}<button class="primary-button">Calculate production</button></form>`) + panel("Production report",`<div id="manufacturing-result" class="result-box"><div class="empty-state"><p>Awaiting calculation</p></div></div><div id="manufacturing-chart" class="chart"></div>`);
  $("#manufacturing-form").onsubmit=async e=>{e.preventDefault();const fd=new FormData(e.target);const body=Object.fromEntries([...fd].map(([k,v])=>[k,Number(v)]));try{const d=await api("/api/industries/manufacturing",body);showResult($("#manufacturing-result"),d);plotLine($("#manufacturing-chart"),["Gross material","Consumed","Waste"],[d.gross_material,d.material_consumed,d.waste],"Material allocation");toast("Production analysis complete")}catch(e){$("#manufacturing-result").innerHTML=`<div class="warning">${escapeHTML(e.message)}</div>`}};
}

function logistics(el) {
  el.innerHTML=panel("Transportation model",`<form id="logistics-form"><div class="field"><label>Supply quantities</label><textarea name="supply">100
80</textarea></div><div class="field"><label>Destination demand</label><textarea name="demand">90
70
20</textarea></div><div class="field"><label>Cost matrix (comma separated rows)</label><textarea name="costs">8,6,10
9,7,4</textarea></div><button class="primary-button">Optimise allocation</button></form>`) + panel("Allocation result",`<div id="logistics-result" class="result-box"><div class="empty-state"><p>Awaiting optimisation</p></div></div>`);
  $("#logistics-form").onsubmit=async e=>{e.preventDefault();const fd=new FormData(e.target);const supply=fd.get("supply").split("\n").map(Number);const demand=fd.get("demand").split("\n").map(Number);const cost_matrix=fd.get("costs").split("\n").map(r=>r.split(",").map(Number));try{const d=await api("/api/industries/logistics",{supply,demand,cost_matrix});showResult($("#logistics-result"),d);toast("Transportation allocation calculated")}catch(e){$("#logistics-result").innerHTML=`<div class="warning">${escapeHTML(e.message)}</div>`}};
}

function agriculture(el) {
  el.innerHTML=panel("Crop resource model",`<form id="agriculture-form">${field("Land area","land_area","10","number",{step:"0.1"})}${field("Water","water","100","number",{step:"1"})}${field("Fertiliser","fertilizer","50","number",{step:"1"})}${field("Water cost","water_cost","0.1","number",{step:"0.01"})}${field("Fertiliser cost","fertilizer_cost","1","number",{step:"0.01"})}${field("Crop selling price","crop_price","5","number",{step:"0.01"})}<div class="field"><label>Yield parameters a,b,c,d,e,g</label><input name="params" value="10,0.2,0.15,0.001,0.002,0.0005"></div><button class="primary-button">Estimate yield</button></form>`) + panel("Yield report",`<div id="agriculture-result" class="result-box"><div class="empty-state"><p>Awaiting estimate</p></div></div><div class="warning" style="margin-top:12px">Illustrative response model: omitted factors include soil, climate, crop variety, pests, and seasonal variation.</div>`);
  $("#agriculture-form").onsubmit=async e=>{e.preventDefault();const fd=new FormData(e.target);const values=fd.get("params").split(",").map(Number);const yield_params={a:values[0],b:values[1],c:values[2],d:values[3],e:values[4],g:values[5]};const body={land_area:Number(fd.get("land_area")),water:Number(fd.get("water")),fertilizer:Number(fd.get("fertilizer")),water_cost:Number(fd.get("water_cost")),fertilizer_cost:Number(fd.get("fertilizer_cost")),crop_price:Number(fd.get("crop_price")),yield_params};try{const d=await api("/api/industries/agriculture",body);showResult($("#agriculture-result"),d);toast("Agricultural estimate complete")}catch(e){$("#agriculture-result").innerHTML=`<div class="warning">${escapeHTML(e.message)}</div>`}};
}

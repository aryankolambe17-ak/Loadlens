document.addEventListener("DOMContentLoaded", () => {
  const products = [
    {name:"Product A",price:45,variable_cost:18,quantity:80,capacity:150,demand_limit:120},
    {name:"Product B",price:65,variable_cost:31,quantity:55,capacity:100,demand_limit:90},
  ];
  const list = document.getElementById("product-list");
  list.innerHTML = products.map((item) => `<div class="form-row product-row">${Object.entries(item).map(([key,value]) => `<div class="form-group"><label>${key.replaceAll("_"," ")}</label><input class="form-control" data-field="${key}" ${typeof value==="number"?'type="number" step="any"':''} value="${value}"></div>`).join("")}</div>`).join("");
  document.getElementById("calculate-business").addEventListener("click", async () => {
    const values = [...list.querySelectorAll(".product-row")].map((row) => {
      const item = {};
      row.querySelectorAll("[data-field]").forEach((input) => item[input.dataset.field] = input.type==="number" ? Number(input.value) : input.value);
      return item;
    });
    const response = await fetch("/api/business/calculate",{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify({products:values,fixed_cost:Number(document.getElementById("fixed-cost").value)})});
    const data = await response.json();
    const error = document.getElementById("business-error");
    if (!response.ok) { error.hidden=false; error.textContent=data.error; return; }
    error.hidden=true;
    document.getElementById("business-revenue").textContent=data.revenue.toFixed(2);
    document.getElementById("business-cost").textContent=(data.variable_cost+data.fixed_cost).toFixed(2);
    document.getElementById("business-profit").textContent=data.profit.toFixed(2);
    document.getElementById("business-output").innerHTML=`<p><strong>Model:</strong> ${data.expression}</p><p><strong>Gradient:</strong> [${data.gradient.map((value)=>value.toFixed(2)).join(", ")}]</p><p><strong>Hessian:</strong> ${data.hessian.map(row=>`[${row.join(", ")}]`).join("<br>")}</p><p><strong>Constraints:</strong> ${data.all_constraints_feasible?"All selected quantities are feasible":"One or more quantities exceed a limit"}</p><p>${data.assumptions}</p>`;
  });
});

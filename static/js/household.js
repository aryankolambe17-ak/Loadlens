document.addEventListener("DOMContentLoaded", () => {
  const list = document.getElementById("appliance-list");
  const defaults = [
    {name:"Refrigerator",power_watts:150,quantity:1,hours_per_day:24,days_per_month:30},
    {name:"Air conditioner",power_watts:1200,quantity:1,hours_per_day:6,days_per_month:30},
  ];
  const render = () => {
    list.innerHTML = defaults.map((item,index) => `<div class="form-row appliance-row"><div class="form-group"><label>Appliance</label><input class="form-control" data-field="name" value="${item.name}"></div><div class="form-group"><label>Power (W)</label><input class="form-control" data-field="power_watts" type="number" min="0" value="${item.power_watts}"></div><div class="form-group"><label>Quantity</label><input class="form-control" data-field="quantity" type="number" min="1" value="${item.quantity}"></div><div class="form-group"><label>Hours/day</label><input class="form-control" data-field="hours_per_day" type="number" min="0" max="24" step=".1" value="${item.hours_per_day}"></div><div class="form-group"><label>Days/month</label><input class="form-control" data-field="days_per_month" type="number" min="0" max="31" value="${item.days_per_month}"></div></div>`).join("");
  };
  render();
  document.getElementById("add-appliance").addEventListener("click", () => {
    const row = document.createElement("div");
    row.className = "form-row appliance-row";
    row.innerHTML = `<div class="form-group"><label>Appliance</label><input class="form-control" data-field="name" value="New appliance"></div><div class="form-group"><label>Power (W)</label><input class="form-control" data-field="power_watts" type="number" min="0" value="100"></div><div class="form-group"><label>Quantity</label><input class="form-control" data-field="quantity" type="number" min="1" value="1"></div><div class="form-group"><label>Hours/day</label><input class="form-control" data-field="hours_per_day" type="number" min="0" max="24" step=".1" value="1"></div><div class="form-group"><label>Days/month</label><input class="form-control" data-field="days_per_month" type="number" min="0" max="31" value="30"></div>`;
    list.appendChild(row);
  });
  document.getElementById("calculate-household").addEventListener("click", async () => {
    const appliances = [...list.querySelectorAll(".appliance-row")].map((row) => {
      const values = {};
      row.querySelectorAll("[data-field]").forEach((input) => values[input.dataset.field] = input.dataset.field === "name" ? input.value : Number(input.value));
      return values;
    });
    const response = await fetch("/api/household/calculate", {method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify({appliances,tariff:{rate:Number(document.getElementById("tariff").value)},fixed_charges:Number(document.getElementById("fixed").value),other_charges:0})});
    const data = await response.json();
    const error = document.getElementById("household-error");
    if (!response.ok) { error.hidden=false; error.textContent=data.error; return; }
    error.hidden=true;
    document.getElementById("household-kwh").textContent=`${data.monthly_kwh} kWh`;
    document.getElementById("household-cost").textContent=data.monthly_cost.toFixed(2);
    document.getElementById("household-annual").textContent=data.annual_cost.toFixed(2);
    document.getElementById("household-assumptions").textContent=data.assumptions;
    Plotly.react("household-chart",[{
      x:data.appliances.map((item)=>item.name),y:data.appliances.map((item)=>item.monthly_kwh),type:"bar",marker:{color:"#65d6bd"}
    }],{margin:{l:45,r:20,t:20,b:70},paper_bgcolor:"rgba(0,0,0,0)",plot_bgcolor:"rgba(0,0,0,0)",font:{color:"#f3f7fb"},xaxis:{gridcolor:"#273650"},yaxis:{title:"kWh/month",gridcolor:"#273650"}},{responsive:true});
  });
});

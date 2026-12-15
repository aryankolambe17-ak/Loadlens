document.addEventListener("DOMContentLoaded", () => {
  const form = document.getElementById("upload-form");
  form.addEventListener("submit", async (event) => {
    event.preventDefault();
    const body = new FormData(form);
    const response = await fetch("/api/datasets/upload",{method:"POST",body});
    const data = await response.json();
    const error = document.getElementById("dataset-error");
    if (!response.ok) { error.hidden=false; error.textContent=data.error; return; }
    error.hidden=true;
    const metadata = data.metadata;
    document.getElementById("dataset-health").innerHTML=`<p><strong>${metadata.filename}</strong>: ${metadata.rows} rows, ${metadata.columns.length} columns.</p><p>Missing values: ${Object.values(metadata.missing_values).reduce((a,b)=>a+b,0)} · Invalid numeric values: ${Object.values(metadata.invalid_numeric_values).reduce((a,b)=>a+b,0)} · Potential outliers: ${Object.values(metadata.outlier_counts).reduce((a,b)=>a+b,0)}</p>`;
    const columns = metadata.columns;
    document.getElementById("dataset-preview").innerHTML=`<table><thead><tr>${columns.map((column)=>`<th>${column}</th>`).join("")}</tr></thead><tbody>${data.preview.map((row)=>`<tr>${columns.map((column)=>`<td>${row[column] ?? ""}</td>`).join("")}</tr>`).join("")}</tbody></table>`;
  });
});

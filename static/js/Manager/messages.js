document.getElementById("chatSearch")?.addEventListener("input", (e) => {
  const q = e.target.value.toLowerCase();
  document.querySelectorAll(".dialog").forEach((d) => {
    d.style.display = d.innerText.toLowerCase().includes(q) ? "" : "none";
  });
});

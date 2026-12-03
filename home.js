// The home page demo: one tap fills today's cell. Nothing is stored or sent.
const past = ["3","3","2f","2f","2f","3","4","4",null,"3","3","4","5","4","3",null,"2f","1f","2"];
const grid = document.getElementById("grid");
"SMTWTFS".split("").forEach(d => { const s = document.createElement("span"); s.className = "pad"; s.textContent = d; grid.append(s); });
for (let i = 0; i < 2; i++) { const s = document.createElement("span"); s.className = "pad"; grid.append(s); }
let today;
for (let d = 1; d <= 31; d++) {
  const s = document.createElement("span"); s.textContent = d;
  const v = past[d - 1];
  if (d < 20) s.className = v ? "g" + v[0] + (v.endsWith("f") ? " f" : "") : "none";
  else if (d === 20) { s.className = "today"; today = s; }
  else s.className = "future";
  grid.append(s);
}
const labels = ["", "Very low", "Low", "Okay", "Good", "Very good"];
const say = document.getElementById("say"), count = document.getElementById("count"), flare = document.querySelector(".flare");
let value = 0;
function render() {
  const isFlare = flare.getAttribute("aria-pressed") === "true";
  today.className = "today" + (value ? " set g" + value : "") + (isFlare && value ? " f" : "");
  if (!value) return;
  count.textContent = "18 of 20 days logged";
  say.innerHTML = "<strong>" + value + ", " + labels[value].toLowerCase() + (isFlare ? ", flare day" : "") + ". That is a logged day.</strong> In Betony you can stop here, or add symptoms, medications and a note.";
}
document.querySelectorAll(".scale button").forEach(b => b.addEventListener("click", () => {
  value = +b.dataset.v;
  document.querySelectorAll(".scale button").forEach(x => x.setAttribute("aria-pressed", x === b));
  render();
}));
flare.addEventListener("click", () => { flare.setAttribute("aria-pressed", flare.getAttribute("aria-pressed") !== "true"); render(); });

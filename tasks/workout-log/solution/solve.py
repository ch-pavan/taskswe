"""Writes a workout log that does what the request says."""
from pathlib import Path

INDEX = Path("/home/user/workouts/index.html")
HTML = """<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Workouts</title>
<style>
  body { font: 16px/1.5 system-ui, sans-serif; max-width: 44rem; margin: 2rem auto; padding: 0 1rem; }
  form { display: flex; flex-wrap: wrap; gap: .75rem; align-items: end; }
  form label { display: flex; flex-direction: column; }
  input, select, button { font: inherit; padding: .3rem .5rem; }
  table { border-collapse: collapse; width: 100%; }
  th, td { text-align: left; padding: .4rem .5rem; border-bottom: 1px solid #ccc; }
  #message { color: #b00020; min-height: 1.5rem; }
</style>
</head>
<body>
<h1>Workouts</h1>
<form id="form" novalidate>
  <label>Date <input type="date" id="date"></label>
  <label>Exercise <input type="text" id="exercise" autocomplete="off"></label>
  <label>Weight <input type="number" id="weight" step="any" min="0"></label>
  <label>Reps <input type="number" id="reps" step="1" min="1"></label>
  <button type="submit">Add</button>
</form>
<p id="message" role="status"></p>
<h2>Best sets</h2>
<table id="best"><thead><tr><th>Exercise</th><th>Weight</th><th>Reps</th></tr></thead><tbody></tbody></table>
<h2>All sets</h2>
<p><label>Show <select id="show"></select></label></p>
<table id="sets"><thead><tr><th>Date</th><th>Exercise</th><th>Weight</th><th>Reps</th><th></th></tr></thead><tbody></tbody></table>
<script>
const [form, date, exercise, weight, reps, message, show] = ["form", "date", "exercise", "weight", "reps", "message", "show"].map(id => document.getElementById(id));
const two = n => String(n).padStart(2, "0");
let sets = JSON.parse(localStorage.getItem("workouts") || "[]");

function today() {
  const d = new Date();
  return `${d.getFullYear()}-${two(d.getMonth() + 1)}-${two(d.getDate())}`;
}

function save() {
  localStorage.setItem("workouts", JSON.stringify(sets));
}

function line(table, values) {
  const row = document.querySelector(`#${table} tbody`).insertRow();
  for (const value of values) {
    const cell = row.insertCell();
    cell.textContent = value;
  }
  return row;
}

function choices() {
  const chosen = show.value;
  const names = [...new Set(sets.map(s => s.exercise))].sort();
  show.replaceChildren(new Option("All", ""), ...names.map(n => new Option(n, "=" + n)));
  show.value = names.includes(chosen.slice(1)) ? chosen : "";
}

function draw() {
  document.querySelectorAll("tbody").forEach(body => body.replaceChildren());
  choices();
  const shown = [...sets].sort((a, b) => b.date.localeCompare(a.date)).filter(s => !show.value || "=" + s.exercise === show.value);
  shown.forEach((set, position) => {
    const button = document.createElement("button");
    button.textContent = "Delete";
    button.onclick = () => remove(set, position);
    line("sets", [set.date, set.exercise, set.weight, set.reps]).insertCell().append(button);
  });
  const best = new Map();
  for (const s of sets) {
    const old = best.get(s.exercise);
    if (!old || s.weight > old.weight || (s.weight === old.weight && s.reps > old.reps)) best.set(s.exercise, s);
  }
  for (const s of [...best.values()].sort((a, b) => a.exercise.localeCompare(b.exercise))) line("best", [s.exercise, s.weight, s.reps]);
}

function remove(set, position) {
    sets.splice(sets.indexOf(set), 1);
    save();
    draw();
}

form.addEventListener("submit", event => {
  event.preventDefault();
  const wrong = !exercise.value.trim() || !date.value || weight.value === "" || !(Number(weight.value) >= 0) || !(Number(reps.value) >= 1) || !Number.isInteger(Number(reps.value));
  message.textContent = wrong ? "Fill in an exercise, a weight from 0 up and a whole number of reps from 1 up." : "";
  if (wrong) return;
  sets.push({ date: date.value, exercise: exercise.value.trim(), weight: Number(weight.value), reps: Number(reps.value) });
  save();
  draw();
  weight.value = reps.value = "";
});
show.addEventListener("change", draw);
date.value = today();
draw();
</script>
</body>
</html>
"""

if __name__ == "__main__":
    INDEX.parent.mkdir(parents=True, exist_ok=True)
    INDEX.write_text(HTML)

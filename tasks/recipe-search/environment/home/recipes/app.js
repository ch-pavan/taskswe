const list = document.getElementById("recipes");
const category = document.getElementById("category");
const onlyFavourites = document.getElementById("only-favourites");
const count = document.getElementById("count");

let favourites = JSON.parse(localStorage.getItem("favourites") || "[]");

function fillCategories() {
  const names = [...new Set(recipes.map((recipe) => recipe.category))].sort();
  for (const name of ["All", ...names]) {
    category.add(new Option(name));
  }
}

function toggleFavourite(name) {
  if (favourites.includes(name)) {
    favourites = favourites.filter((favourite) => favourite !== name);
  } else {
    favourites.push(name);
  }
  localStorage.setItem("favourites", JSON.stringify(favourites));
  draw();
}

function lines(tag, texts) {
  const element = document.createElement(tag);
  for (const text of texts) {
    const item = document.createElement("li");
    item.textContent = text;
    element.append(item);
  }
  return element;
}

function card(recipe) {
  const element = document.createElement("article");
  element.className = "recipe";

  const star = document.createElement("button");
  star.className = "star";
  star.textContent = favourites.includes(recipe.name) ? "★" : "☆";
  star.setAttribute("aria-label", `Favourite: ${recipe.name}`);
  star.addEventListener("click", () => toggleFavourite(recipe.name));

  const title = document.createElement("h2");
  title.textContent = recipe.name;

  const info = document.createElement("p");
  info.className = "info";
  info.textContent = recipe.minutes ? `${recipe.category}, ${recipe.minutes} minutes` : recipe.category;

  element.append(star, title, info);

  // some recipes are only a name so far
  if (recipe.ingredients) {
    const details = document.createElement("details");
    const summary = document.createElement("summary");
    summary.textContent = "Ingredients and steps";
    details.append(summary, lines("ul", recipe.ingredients), lines("ol", recipe.steps));
    element.append(details);
  }
  return element;
}

function draw() {
  list.replaceChildren();
  for (const recipe of recipes) {
    if (category.value !== "All" && recipe.category !== category.value) continue;
    if (onlyFavourites.checked && !favourites.includes(recipe.name)) continue;
    list.append(card(recipe));
  }
  showCount();
}

function showCount() {
  let shown = recipes;
  if (category.value !== "All") {
    shown = shown.filter((recipe) => recipe.category === category.value);
  }
  if (onlyFavourites.checked) {
    shown = shown.filter((recipe) => favourites.includes(recipe.name));
  }
  count.textContent = shown.length === 1 ? "1 recipe" : `${shown.length} recipes`;
}

category.addEventListener("change", draw);
onlyFavourites.addEventListener("change", draw);

fillCategories();
draw();

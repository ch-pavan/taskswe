"""Adds the search box."""
from pathlib import Path

HERE = Path("/home/user/recipes")
OLD_FILTER = """  for (const recipe of recipes) {
    if (category.value !== "All" && recipe.category !== category.value) continue;
    if (onlyFavourites.checked && !favourites.includes(recipe.name)) continue;
    list.append(card(recipe));
  }
"""
NEW_FILTER = """  for (const recipe of recipes.filter(isShown)) {
    list.append(card(recipe));
  }
"""
OLD_COUNT = """  let shown = recipes;
  if (category.value !== "All") {
    shown = shown.filter((recipe) => recipe.category === category.value);
  }
  if (onlyFavourites.checked) {
    shown = shown.filter((recipe) => favourites.includes(recipe.name));
  }
"""
NEW_COUNT = """  const shown = recipes.filter(isShown);
  nothing.hidden = shown.length > 0;
"""
SEARCH = """// without capitals and accents
function plain(text) {
  return text.normalize("NFD").replace(/\\p{M}/gu, "").toLowerCase();
}

function isShown(recipe) {
  if (category.value !== "All" && recipe.category !== category.value) return false;
  if (onlyFavourites.checked && !favourites.includes(recipe.name)) return false;
  const words = plain(search.value).split(/\\s+/).filter(Boolean);
  const text = plain([recipe.name, ...(recipe.ingredients || [])].join("\\n"));
  return words.every((word) => text.includes(word));
}

"""


def change(index, app):
    def swap(text, old, new):
        assert text.count(old) == 1, old
        return text.replace(old, new)

    index = swap(index, '      <label>Category', '      <label>Search <input type="search" id="search"></label>\n      <label>Category')
    index = swap(index, '    <p id="count"></p>\n', '    <p id="count"></p>\n    <p id="nothing" hidden>No recipes found</p>\n')
    app = swap(app, 'const count = document.getElementById("count");\n', 'const count = document.getElementById("count");\nconst search = document.getElementById("search");\nconst nothing = document.getElementById("nothing");\n')
    app = swap(app, OLD_FILTER, NEW_FILTER)
    app = swap(app, OLD_COUNT, NEW_COUNT)
    app = swap(app, "function draw() {", SEARCH + "function draw() {")
    app = swap(app, 'category.addEventListener("change", draw);\n', 'search.addEventListener("input", draw);\ncategory.addEventListener("change", draw);\n')
    return {"index.html": index, "app.js": app}


if __name__ == "__main__":
    for name, text in change((HERE / "index.html").read_text(), (HERE / "app.js").read_text()).items():
        (HERE / name).write_text(text)

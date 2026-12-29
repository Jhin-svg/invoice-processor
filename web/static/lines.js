// "Add a line" copies the empty row from the page's template.
document.getElementById("add-line").addEventListener("click", () => {
  const rows = document.getElementById("lines");
  rows.append(document.getElementById("new-line").content.cloneNode(true));
  rows.lastElementChild.querySelector("input").focus();
});

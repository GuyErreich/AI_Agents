(function () {
  var links = Array.prototype.slice.call(document.querySelectorAll(".index-link"));
  var panels = Array.prototype.slice.call(document.querySelectorAll(".detail"));
  if (!panels.length) { return; }
  function currentId() {
    var id = decodeURIComponent(location.hash.slice(1));
    var known = panels.some(function (panel) { return panel.id === id; });
    return known ? id : panels[0].id;
  }
  function show() {
    var id = currentId();
    panels.forEach(function (panel) { panel.hidden = panel.id !== id; });
    links.forEach(function (link) {
      if (link.getAttribute("href") === "#" + id) {
        link.setAttribute("aria-current", "page");
      } else {
        link.removeAttribute("aria-current");
      }
    });
    return id;
  }
  show();
  window.addEventListener("hashchange", function () {
    var panel = document.getElementById(show());
    if (panel) { panel.scrollIntoView(); }
  });
})();

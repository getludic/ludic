// Finds what a look broke on a page. It returns lines of text for render.py.
(width) => {
  const context = Object.assign(document.createElement("canvas"), { width: 1, height: 1 })
    .getContext("2d", { willReadFrequently: true });
  const known = new Map();
  // Any color of CSS as [red, green, blue, alpha]
  const read = (color) => {
    if (!known.has(color)) {
      context.clearRect(0, 0, 1, 1);
      context.fillStyle = color;
      context.fillRect(0, 0, 1, 1);
      const [r, g, b, a] = context.getImageData(0, 0, 1, 1).data;
      known.set(color, [r, g, b, a / 255]);
    }
    return known.get(color);
  };
  const mix = (top, below, more = 1) =>
    [0, 1, 2].map((i) => top[i] * top[3] * more + below[i] * (1 - top[3] * more));
  const light = (color) => {
    const [r, g, b] = color.map((x) =>
      (x /= 255) <= 0.04045 ? x / 12.92 : ((x + 0.055) / 1.055) ** 2.4);
    return 0.2126 * r + 0.7152 * g + 0.0722 * b;
  };
  const contrast = (one, other) => {
    const [a, b] = [light(one), light(other)].sort((x, y) => y - x);
    return (a + 0.05) / (b + 0.05);
  };
  // The background under an element, or null if there is a picture or a gradient
  const under = (element) => {
    const layers = [];
    for (let x = element; x; x = x.parentElement) {
      const style = getComputedStyle(x);
      // The picture of a select is only its arrow
      if (style.backgroundImage !== "none" && x.localName !== "select") return null;
      const color = read(style.backgroundColor);
      if (color[3]) layers.push(color);
      if (color[3] === 1) break;
    }
    const page = getComputedStyle(document.documentElement).colorScheme === "dark" ? 18 : 255;
    return layers.reverse().reduce((below, top) => mix(top, below), [page, page, page]);
  };
  const opacity = (element) => {
    let result = 1;
    for (let x = element; x; x = x.parentElement) result *= getComputedStyle(x).opacity;
    return result;
  };
  const name = (x) => {
    const names = [...x.classList].map((y) => "." + y).join("");
    const parent = x.parentElement && x.parentElement !== document.body
      ? [...x.parentElement.classList].map((y) => "." + y).join("") || x.parentElement.localName
      : "";
    return (parent && parent + " > ") + x.localName + names;
  };
  const found = new Map();
  const add = (key, text) => {
    const item = found.get(key);
    if (item) item.count += 1;
    else found.set(key, { text, count: 1 });
  };
  const check = (element, color, text, least = 4.5) => {
    if (element.closest(":disabled, [aria-disabled=true]")) return;
    const below = under(element);
    if (!below) return add("picture" + name(element), `on a picture or gradient, look at it: ${name(element)}`);
    const shown = mix(read(color), below, opacity(element));
    const value = contrast(shown, below);
    if (value < least) {
      add(name(element) + shown + below, `contrast ${value.toFixed(2)} of "${text.trim().slice(0, 30)}" in ${name(element)}`);
    }
  };

  const walker = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT);
  const range = document.createRange();
  while (walker.nextNode()) {
    const node = walker.currentNode, element = node.parentElement;
    if (!node.data.trim() || element.closest("script, style, option, title")) continue;
    range.selectNodeContents(node);
    const box = range.getBoundingClientRect();
    const style = getComputedStyle(element);
    if (box.width < 2 || box.height < 2 || style.visibility !== "visible") continue;
    check(element, element instanceof SVGElement ? style.fill : style.color, node.data);
  }
  // An icon in the color of the text around it
  const own = '[fill="currentColor" i], [stroke="currentColor" i]';
  for (const x of document.querySelectorAll("svg")) {
    const style = getComputedStyle(x);
    if (!x.getBoundingClientRect().width || style.visibility !== "visible") continue;
    if (under(x) && (x.matches(own) || x.querySelector(own))) check(x, style.color, "an icon", 3);
  }
  for (const x of document.querySelectorAll("input, select, textarea")) {
    const box = x.getBoundingClientRect(), style = getComputedStyle(x);
    if (!box.width || ["checkbox", "radio", "range", "hidden", "file"].includes(x.type)) continue;
    if (x.value) check(x, style.color, x.value);
    else if (x.placeholder) check(x, getComputedStyle(x, "::placeholder").color, x.placeholder);
    if (x.disabled) continue;
    const around = under(x.parentElement), inside = under(x) ?? around;
    if (!around) continue;
    const lines = ["Top", "Right", "Bottom", "Left"]
      .filter((y) => parseFloat(style[`border${y}Width`]) && style[`border${y}Style`] !== "none")
      .map((y) => contrast(mix(read(style[`border${y}Color`]), around), around));
    const value = Math.max(1, contrast(inside, around), ...lines);
    if (value < 3) add("line" + name(x) + around, `line of a field ${value.toFixed(2)}: ${name(x)}`);
  }

  // Browsers draw icons, arrows and scrollbars in black, or in white for a dark area.
  // What has a background from the browser is right in both.
  for (const x of document.querySelectorAll("body *")) {
    const style = getComputedStyle(x), box = x.getBoundingClientRect();
    const isField = x.matches("input, select, textarea")
      && !["checkbox", "radio", "range", "hidden", "file"].includes(x.type);
    const isScrolled = /auto|scroll/.test(style.overflowY) && x.scrollHeight > x.clientHeight + 1;
    if (!box.width || !(isField || isScrolled)) continue;
    const below = under(x), scheme = style.colorScheme.includes("dark") ? "dark" : "light";
    if (below && contrast(scheme === "dark" ? [255, 255, 255] : [0, 0, 0], below) < 4) {
      add("scheme" + name(x) + scheme + below, `a ${scheme} color-scheme on ${below.map(Math.round)}: ${name(x)}`);
    }
  }

  // What is in something that scrolls or cuts is not too wide
  const isCut = (x) => {
    for (let y = x.parentElement; y && y !== document.body; y = y.parentElement) {
      if (getComputedStyle(y).overflowX !== "visible") return true;
    }
    return false;
  };
  const wide = new Set();
  for (const x of document.querySelectorAll("body *")) {
    const box = x.getBoundingClientRect();
    if (box.width < 2 || (box.right <= width + 1 && box.left >= -1) || isCut(x)) continue;
    wide.add(x);
    if (wide.has(x.parentElement)) continue; // Only the outer one is worth a line
    add("wide" + name(x), `too wide, from ${Math.round(box.left)} to ${Math.round(box.right)}: ${name(x)}`);
  }

  // On a computer, the links of the menu in the bar are in one row
  for (const menu of width > 1000 ? document.querySelectorAll(".navbar nav, body > header nav") : []) {
    const boxes = [...menu.querySelectorAll("a, button")]
      .map((x) => x.getBoundingClientRect()).filter((x) => x.width && x.height);
    const last = Math.max(...boxes.map((x) => x.top)), first = Math.min(...boxes.map((x) => x.bottom));
    if (last >= first) add("menu" + name(menu), `the menu is not in one row: ${name(menu)}`);
  }

  // The places of the lines of a text
  const lines = (node) => {
    range.selectNodeContents(node);
    return [...range.getClientRects()].filter((x) => x.width && x.height);
  };
  // No word of a name in a list of facts is broken while there is place in its line
  for (const title of document.querySelectorAll("dl > dt")) {
    const list = title.parentElement, value = title.nextElementSibling;
    if (!value || value.localName !== "dd") continue;
    const inside = (x) => {
      const style = getComputedStyle(x);
      return x.clientWidth - parseFloat(style.paddingLeft) - parseFloat(style.paddingRight);
    };
    let free = inside(list) - title.offsetWidth + inside(title);
    if (value.getBoundingClientRect().top < title.getBoundingClientRect().bottom - 1) {
      // A value with more lines needs its whole column
      const isLong = new Set(lines(value).map((x) => Math.round(x.top))).size > 1;
      const own = range.getBoundingClientRect().width + value.offsetWidth - inside(value);
      free -= (parseFloat(getComputedStyle(list).columnGap) || 0) + (isLong ? value.offsetWidth : own);
    }
    const names = document.createTreeWalker(title, NodeFilter.SHOW_TEXT);
    while (names.nextNode()) {
      for (const { 0: word, index } of names.currentNode.data.matchAll(/[^\s-]+/g)) {
        range.setStart(names.currentNode, index);
        range.setEnd(names.currentNode, index + word.length);
        const parts = [...range.getClientRects()].filter((x) => x.width > 1);
        const size = parts.reduce((sum, x) => sum + x.width, 0);
        if (new Set(parts.map((x) => Math.round(x.top))).size > 1 && size <= free) {
          add("word" + word, `the word "${word}" is broken, but it needs ${Math.round(size)} of ${Math.round(free)} px`);
        }
      }
    }
  }
  const middle = (boxes) =>
    (Math.min(...boxes.map((x) => x.top)) + Math.max(...boxes.map((x) => x.bottom))) / 2;
  for (const bar of document.querySelectorAll(".navbar-content")) {
    const texts = document.createTreeWalker(bar, NodeFilter.SHOW_TEXT);
    while (texts.nextNode() && !texts.currentNode.data.trim());
    const title = texts.currentNode, menu = bar.querySelector("nav");
    if (title === bar || (menu && menu.contains(title))) continue;
    const rows = lines(title), size = parseFloat(getComputedStyle(title.parentElement).fontSize);
    if (!rows.length) continue;

    // A large name with two lines is a heading and not a paragraph
    const step = Math.max(0, ...rows.slice(1).map((x, i) => x.top - rows[i].top));
    if (size > 1.15 * parseFloat(getComputedStyle(document.body).fontSize) && step > 1.4 * size) {
      add("lines", `the lines of the name in the bar are ${Math.round(step)} px apart, with letters of ${Math.round(size)} px`);
    }

    // Next to the name and what is below it, the links are not at an edge of the bar. On
    // one line with it, they are a little lower, because the name is larger.
    const left = lines([...bar.children].find((x) => x.contains(title)) ?? title);
    const links = menu ? [...menu.querySelectorAll("a, button")].flatMap(lines) : [];
    if (!links.length || Math.min(...links.map((x) => x.top)) >= Math.max(...left.map((x) => x.bottom))) continue;
    const lower = Math.round(middle(links) - middle(left));
    if (lower < -4 || lower > 12) {
      add("edge", `the links are ${Math.abs(lower)} px ${lower < 0 ? "higher" : "lower"} than the name in the bar`);
    }
  }
  return [...found.values()].map((x) => x.text + (x.count > 1 ? ` (${x.count} times)` : ""));
}

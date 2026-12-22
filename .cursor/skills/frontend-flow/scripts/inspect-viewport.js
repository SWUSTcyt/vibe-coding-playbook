// 在目标页面稳定后按 references/visual-pass.md 调用。字符串表达式需显式传参执行。
// 仅检查当前文档的布局，不读取正文，不滚动，不触发操作。
(selectors = []) => {
  const root = document.documentElement;
  const scroller = document.scrollingElement || root;
  const width = scroller.clientWidth;
  const height = scroller.clientHeight;
  const measure = el => {
    const r = el.getBoundingClientRect();
    const disabled = el.matches(":disabled") || !!el.closest('[aria-disabled="true"],[inert]');
    let visible = r.width > 0 && r.height > 0 && getComputedStyle(el).visibility === "visible";
    let left = 0, top = 0, right = width, bottom = height;

    // 视口内的元素仍可能被固定高度的容器裁掉。
    for (let p = el; p && visible; p = p.parentElement) {
      const s = getComputedStyle(p);
      if (+s.opacity === 0 || s.display === "none" || s.contentVisibility === "hidden") visible = false;
      if (p === el || p === root || p === scroller || s.display === "contents") continue;
      if (s.overflowX === "visible" && s.overflowY === "visible") continue;
      const box = p.getBoundingClientRect();
      if (s.overflowX !== "visible") {
        left = Math.max(left, box.left + p.clientLeft);
        right = Math.min(right, box.left + p.clientLeft + p.clientWidth);
      }
      if (s.overflowY !== "visible") {
        top = Math.max(top, box.top + p.clientTop);
        bottom = Math.min(bottom, box.top + p.clientTop + p.clientHeight);
      }
    }
    const area = Math.max(0, Math.min(right, r.right) - Math.max(left, r.left))
               * Math.max(0, Math.min(bottom, r.bottom) - Math.max(top, r.top));
    const inView = visible && area > 0;
    const clipped = visible && (r.top < top - 0.5 || r.left < left - 0.5 ||
                                r.bottom > bottom + 0.5 || r.right > right + 0.5);
    const hit = inView && document.elementFromPoint(r.x + r.width / 2, r.y + r.height / 2);
    return {
      inView, clipped, disabled, centerHit: inView ? !!hit && el.contains(hit) : null,
      box: [r.x, r.y, r.width, r.height].map(Math.round)
    };
  };
  const targets = selectors.map(selector => {
    const nodes = document.querySelectorAll(selector);
    return {selector, count: nodes.length, items: Array.from(nodes, measure)};
  });
  return {width, height, overflowX: Math.max(0, scroller.scrollWidth - width), targets};
}

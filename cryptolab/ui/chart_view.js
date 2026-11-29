export default function(component) {
  const {parentElement, data, setStateValue} = component;
  const button = parentElement.querySelector(".oq-fullscreen");
  let plot, pending;
  const panel = () => document.querySelector(".st-key-market_chart");
  const onFullscreen = () => {
    const element = panel();
    if (!element) return;
    if (document.fullscreenElement === element) document.exitFullscreen();
    else element.requestFullscreen().catch(() => {});
  };
  const onRelayout = event => {
    if (!Object.keys(event).some(key => /^(xaxis2?|yaxis)\.(range|autorange)/.test(key))) return;
    clearTimeout(pending);
    pending = setTimeout(() => {
      const layout = plot?._fullLayout;
      if (!layout) return;
      const ranges = {};
      if (!layout.xaxis.autorange) ranges.xaxis = layout.xaxis.range;
      if (!layout.yaxis.autorange) ranges.yaxis = layout.yaxis.range;
      setStateValue("view", { id: data.id, ranges });
    }, 350);
  };
  const bind = () => {
    const current = panel()?.querySelector(".st-key-oq_price_plot .js-plotly-plot");
    if (current?.on && current !== plot) {
      plot?.removeListener?.("plotly_relayout", onRelayout);
      plot = current;
      plot.on("plotly_relayout", onRelayout);
    }
  };
  button.addEventListener("click", onFullscreen);
  const timer = setInterval(bind, 200);
  bind();
  return () => {
    clearInterval(timer);
    clearTimeout(pending);
    plot?.removeListener?.("plotly_relayout", onRelayout);
    button.removeEventListener("click", onFullscreen);
  };
}

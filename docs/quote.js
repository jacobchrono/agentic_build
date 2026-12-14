"use strict";
// This isolated frame only runs after the user chooses to contact TradingView.
const params = new URLSearchParams(location.search);
const instrument = params.get("symbol");
const news = params.get("kind") === "news";
if (/^(NASDAQ|NYSE):[A-Z]{1,5}$/.test(instrument)) {
  const script = document.createElement("script");
  script.src = news
    ? "https://s3.tradingview.com/external-embedding/embed-widget-timeline.js"
    : "https://s3.tradingview.com/external-embedding/embed-widget-symbol-overview.js";
  script.crossOrigin = "anonymous";
  script.integrity = news
    ? "sha384-QpRNEShl86eKVlWrc0+SPwNXpyWC+Kx1k4wNGe/e3Iy52ksL4IktuvndGVrmwJ08"
    : "sha384-cBtEE8DCz4NZeUOySA/8BHC/B9wmNa+juYlzbCZ2i/g1dF4ZekOJvBC58QrL4W1W";
  script.async = true;
  script.textContent = JSON.stringify(
    news
      ? {
          feedMode: "symbol",
          symbol: instrument,
          displayMode: "regular",
          width: "100%",
          height: "100%",
          locale: "en",
          colorTheme: "light",
          isTransparent: false,
        }
      : {
          symbols: [[instrument.split(":")[1], instrument + "|1D"]],
          autosize: true,
          width: "100%",
          height: "100%",
          locale: "en",
          colorTheme: "light",
          showVolume: true,
          hideDateRanges: false,
          chartOnly: false,
        },
  );
  script.onerror = () => {
    document.querySelector(
      ".tradingview-widget-container__widget",
    ).textContent = news
      ? "News feed unavailable here. Open a news link above."
      : "Chart unavailable here. Use the direct price link above.";
  };
  document.querySelector(".tradingview-widget-container").append(script);
}

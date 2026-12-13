"use strict";
// This isolated frame only runs after the user chooses to contact TradingView.
const instrument = new URLSearchParams(location.search).get("symbol");
if (/^(NASDAQ|NYSE):[A-Z]{1,5}$/.test(instrument)) {
  const script = document.createElement("script");
  script.src =
    "https://s3.tradingview.com/external-embedding/embed-widget-symbol-overview.js";
  script.crossOrigin = "anonymous";
  script.integrity =
    "sha384-cBtEE8DCz4NZeUOySA/8BHC/B9wmNa+juYlzbCZ2i/g1dF4ZekOJvBC58QrL4W1W";
  script.async = true;
  script.textContent = JSON.stringify({
    symbols: [[instrument.split(":")[1], instrument + "|1D"]],
    autosize: true,
    width: "100%",
    height: "100%",
    locale: "en",
    colorTheme: "light",
    showVolume: true,
    hideDateRanges: false,
    chartOnly: false,
  });
  script.onerror = () => {
    document.querySelector(
      ".tradingview-widget-container__widget",
    ).textContent = "Chart unavailable here. Use the direct price link above.";
  };
  document.querySelector(".tradingview-widget-container").append(script);
}

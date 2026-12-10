# Boston interface

The combined app uses a shared presentation layer in `explorer/design.py` and `explorer/insights.css`. `app/streamlit_app.py` registers the six pages with Streamlit's native top navigation, keeping the existing feature URLs. At narrow widths Streamlit collapses navigation into its menu.

Overview uses a local SVG house illustration, slow floating motion and feature cards that reveal on scroll. Working pages use consistent headings, rounded panels, focus indicators and native form controls. On narrow screens the columns stack, including the map and imagery panel. No wheel handlers or injected animation JavaScript intercept scrolling. The system reduced-motion preference disables the presentation animations and transitions; unsupported scroll timelines fall back to visible static content.

`explorer.ui.property_catalog` caches only the recorded property catalog for 300 seconds, keyed by API base URL and property type. The result is reused by Estimate and Explore map. This catalog is a fixed recorded-sales snapshot; a new snapshot appears after TTL expiry or a Streamlit cache clear. User history, predictions and model reports are not cached by this function.

Verification: run the full pytest suite and `scripts.smoke_boston_production` against a temporary API database as described in README. Browser checks should cover the desktop and narrow layouts, page navigation, visible map controls, and scroll reveal. The redesign changes presentation and catalog fetching; it does not change the fitted model, estimation inputs or prediction-history API contract.

"""Presentation styles and a local vector illustration; no JavaScript or network assets."""
import base64
from pathlib import Path
import streamlit as st

STYLE = Path(__file__).with_name("insights.css")
HOUSE = '''<svg xmlns="http://www.w3.org/2000/svg" width="720" height="570" viewBox="0 0 720 570" fill="none">
<defs>
<linearGradient id="wall" x1="280" y1="180" x2="500" y2="480" gradientUnits="userSpaceOnUse"><stop stop-color="#fff"/><stop offset="1" stop-color="#D8E3EF"/></linearGradient>
<linearGradient id="side" x1="470" y1="210" x2="570" y2="430" gradientUnits="userSpaceOnUse"><stop stop-color="#AEBFD3"/><stop offset="1" stop-color="#D1DCE8"/></linearGradient>
<linearGradient id="roof" x1="200" y1="220" x2="480" y2="120" gradientUnits="userSpaceOnUse"><stop stop-color="#31445D"/><stop offset="1" stop-color="#607C99"/></linearGradient>
<linearGradient id="glass" x1="250" y1="270" x2="430" y2="410" gradientUnits="userSpaceOnUse"><stop stop-color="#87BAE6"/><stop offset=".5" stop-color="#E7F4FE"/><stop offset="1" stop-color="#B4CEE3"/></linearGradient>
<radialGradient id="glow"><stop stop-color="#C3DAF5" stop-opacity=".8"/><stop offset="1" stop-color="#F5F7FB" stop-opacity="0"/></radialGradient>
<filter id="shadow" x="-50%" y="-50%" width="200%" height="200%"><feGaussianBlur stdDeviation="18"/></filter>
</defs>
<ellipse cx="355" cy="300" rx="335" ry="255" fill="url(#glow)"/>
<path d="M80 425L350 270L646 433L376 552Z" fill="#B9CDE3" opacity=".25"/>
<path d="M127 448L348 320L588 453L368 580Z" fill="#728DA9" opacity=".2" filter="url(#shadow)"/>
<g stroke="#CAD7E5" stroke-width="1" opacity=".65"><path d="M44 407L321 247M95 440L372 280M146 473L423 313M197 506L474 346M248 539L525 379"/><path d="M134 359L445 532M185 330L496 503M236 301L547 474M287 272L598 445"/></g>
<path d="M202 288L374 187L541 283V419L369 519L202 423Z" fill="url(#wall)"/>
<path d="M374 187L541 283V419L374 516Z" fill="url(#side)"/>
<path d="M202 288L292 164L374 187V516L202 423Z" fill="url(#wall)"/>
<path d="M182 289L287 143L472 238L374 379Z" fill="url(#roof)"/>
<path d="M287 143L393 169L559 267L472 238Z" fill="#7D95AC"/>
<path d="M374 379L472 238L559 267L541 283L472 258L379 393Z" fill="#90A4B9"/>
<path d="M221 324L278 356V421L221 389Z" fill="url(#glass)" stroke="#A5B9CC" stroke-width="4"/>
<path d="M249 340V405M223 356L276 387" stroke="#F8FBFF" stroke-width="4"/>
<path d="M300 368L347 395V486L300 460Z" fill="#607B96"/>
<path d="M309 383L338 399V440L309 424Z" fill="url(#glass)"/><circle cx="338" cy="458" r="3" fill="#DAE6EF"/>
<path d="M400 375L442 350V426L400 451Z" fill="url(#glass)" stroke="#859EB8" stroke-width="4"/>
<path d="M463 338L512 310V385L463 413Z" fill="url(#glass)" stroke="#859EB8" stroke-width="4"/>
<path d="M421 363V439M488 324V398" stroke="#EEF6FC" stroke-width="3"/>
<path d="M285 459L353 497L353 512L285 474Z" fill="#CEDAE4"/><path d="M276 472L353 516L353 530L276 486Z" fill="#DCE5ED"/>
<path d="M166 395L178 388L190 395V427L178 434L166 427Z" fill="#B0C4B5"/>
<ellipse cx="177" cy="365" rx="25" ry="39" fill="#94B29F"/><ellipse cx="167" cy="367" rx="19" ry="31" fill="#AEC8B4"/>
<path d="M576 359V427" stroke="#8CA195" stroke-width="7"/><ellipse cx="576" cy="344" rx="28" ry="43" fill="#AEC4AF"/><ellipse cx="586" cy="343" rx="19" ry="32" fill="#C1D4BE"/>
<path d="M120 267L158 245M547 166L585 188" stroke="#8DAFD2" stroke-width="2" stroke-dasharray="5 7"/>
<circle cx="116" cy="269" r="5" fill="#3C83D6"/><circle cx="590" cy="191" r="5" fill="#3C83D6"/>
</svg>'''


def apply_design():
    st.markdown("<style>" + STYLE.read_text() + "</style>", unsafe_allow_html=True)


def render_hero(boston=False):
    city = "Boston, Massachusetts" if boston else "Ames, Iowa"
    brand = "BOSTON" if boston else "AMES"
    years = "2023–2025 sales · FY26 attributes" if boston else "2006–2010 sales"
    svg = base64.b64encode(HOUSE.encode()).decode()
    st.markdown(f'''<div class="insights-nav"><span class="insights-brand"><span class="brand-dot"></span> {brand}<span class="brand-separator">/</span>INSIGHTS</span><span class="nav-note">A closer look at home value</span><span class="study-pill">DS3500 · Historical study</span></div>
<section class="insights-hero" aria-label="{brand} Housing model insights">
<div class="hero-copy"><div class="eyebrow">THE STORY BEHIND THE PRICE</div>
<h1>A clearer view.<br><span>Of home value.</span></h1>
<p>Explore what shapes a prediction.<br>Then put it beside real homes.</p>
<div class="hero-tags"><span>{city}</span><span>{years}</span></div>
<div class="scroll-cue"><span class="scroll-line"></span> Scroll to explore the model <span aria-hidden="true">↓</span></div></div>
<div class="hero-art"><div class="art-orbit"></div><img class="house-illustration" src="data:image/svg+xml;base64,{svg}" alt="Isometric illustration of a house, representing the property features analyzed by the model">
<div class="art-label label-top"><span class="signal-dot"></span> Real homes. Measurable signals.</div>
<div class="art-label label-bottom"><span class="label-eyebrow">A HOUSE, IN CONTEXT</span><strong>Space. Features. Location.</strong></div></div></section>''', unsafe_allow_html=True)


def section_heading(number, eyebrow, title, description):
    from html import escape
    st.markdown(f'''<div class="section-intro"><span class="section-number">{escape(number)}</span><div><div class="eyebrow">{escape(eyebrow)}</div><h2>{escape(title)}</h2><p>{escape(description)}</p></div></div>''', unsafe_allow_html=True)


def page_header(eyebrow, title, description):
    """A consistent, compact introduction for the application's working pages."""
    from html import escape
    st.markdown(f'''<header class="page-heading"><div class="eyebrow">{escape(eyebrow)}</div><h1>{escape(title)}</h1><p>{escape(description)}</p></header>''', unsafe_allow_html=True)


def home_hero():
    svg = base64.b64encode(HOUSE.encode()).decode()
    st.markdown(f'''<section class="boston-home" aria-label="Boston Housing Explorer">
<div class="home-copy"><div class="home-location"><span class="signal-dot"></span> BOSTON, MASSACHUSETTS</div>
<h1>Every home.<br>A little more<br><span class="home-accent">perspective.</span></h1>
<p>Discover the story behind a price.<br>Explore Boston homes, with data in view.</p>
<div class="home-meta"><span>2023–2025 recorded sales</span><span>11,358 properties</span></div></div>
<div class="home-visual"><div class="home-glow"></div><img class="home-house" src="data:image/svg+xml;base64,{svg}" alt="Architectural house illustration">
<div class="home-float home-float-top"><span class="signal-dot"></span> A place. A price. A perspective.</div>
<div class="home-float home-float-bottom"><span>YOUR NEXT LOOK</span><strong>Closer to home.</strong><small>Boston housing, in context.</small></div></div>
</section>''', unsafe_allow_html=True)


def site_footer():
    st.markdown('''<footer class="boston-footer"><span><strong>Boston Housing</strong> · DS3500</span><span>Historical sales. A more informed perspective.</span></footer>''', unsafe_allow_html=True)

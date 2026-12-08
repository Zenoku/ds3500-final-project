"""Real imagery links and optional official Google panorama embedding."""
import math
import os
from urllib.parse import urlencode
import streamlit as st
import streamlit.components.v1 as components


def imagery_urls(latitude, longitude, key=None):
    lat, lon = float(latitude), float(longitude)
    if not math.isfinite(lat) or not math.isfinite(lon) or not (-90 <= lat <= 90 and -180 <= lon <= 180):
        raise ValueError('Invalid location')
    location = f'{lat:.7f},{lon:.7f}'
    urls = {'streetview': 'https://www.google.com/maps/@?' + urlencode(
        {'api': 1, 'map_action': 'pano', 'viewpoint': location}),
        'map': 'https://www.google.com/maps/search/?' + urlencode({'api': 1, 'query': location}),
        'aerial': 'https://services.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/export?' + urlencode(
            {'bbox': f'{lon-.00125},{lat-.00070},{lon+.00125},{lat+.00070}', 'bboxSR': 4326,
             'imageSR': 3857, 'size': '640,480', 'format': 'jpg', 'f': 'image'})}
    if key:
        urls['embed'] = 'https://www.google.com/maps/embed/v1/streetview?' + urlencode(
            {'key': key, 'location': location, 'radius': 50, 'source': 'outdoor', 'fov': 90})
    return urls


def render_street_view(home):
    """Never manufacture a house photo or claim a panorama exists without checking it."""
    urls = imagery_urls(home['latitude'], home['longitude'], os.environ.get('GOOGLE_MAPS_EMBED_API_KEY'))
    st.markdown('#### A closer look')
    st.caption(home.get('address') or f"PID {home.get('property_id', home.get('source_id', ''))}")
    aerial_tab, street_tab = st.tabs(['Aerial image', '360° street view'])
    with aerial_tab:
        st.image(urls['aerial'], use_container_width=True)
        st.caption('Aerial imagery centered on the selected parcel. The property is at the image center; this is not a verified facade photo. Imagery date varies.')
        st.caption('Source: Esri, Vantor, Earthstar Geographics, and the GIS User Community.')
    with street_tab:
        if 'embed' in urls:
            components.iframe(urls['embed'], height=330, scrolling=False)
            st.caption('Google Street View · Nearest available outdoor panorama within 50 m. It may show another frontage; availability and capture date vary.')
        else:
            st.info('Open a real 360° panorama in Google Maps using the button below.')
            st.caption('Inline panorama is available when the project has a configured Maps Embed API key.')
        st.link_button('Open 360° street view ↗', urls['streetview'], use_container_width=True)
    st.link_button('View this location in Google Maps ↗', urls['map'], use_container_width=True)
    st.caption('Location is a parcel centroid. Condominium units may share a building location. No generated imagery is used.')

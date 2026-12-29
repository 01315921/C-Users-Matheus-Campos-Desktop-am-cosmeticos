import os

OUT_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "static", "images")
os.makedirs(OUT_DIR, exist_ok=True)


def save_svg(name: str, content: str):
    with open(os.path.join(OUT_DIR, name), "w", encoding="utf-8") as f:
        f.write(content.strip() + "\n")


def splash_bottle_svg(
    bg1: str,
    bg2: str,
    arch: str,
    liquid1: str,
    liquid2: str,
    cap1: str,
    cap2: str,
    accent: str,
    title: str,
    subtitle: str,
    shimmer: bool = False,
    petals: str = "",
) -> str:
    shimmer_dots = ""
    if shimmer:
        pts = [
            (255, 310, 2.2), (288, 340, 1.8), (318, 295, 2.5), (270, 410, 1.9),
            (325, 390, 2.1), (260, 465, 2.4), (305, 450, 1.6), (332, 470, 2.2),
            (282, 375, 1.4), (298, 320, 1.7), (264, 355, 1.5), (315, 430, 2.0),
        ]
        shimmer_dots = "\n".join(
            f'<circle cx="{x}" cy="{y}" r="{r}" fill="#FFF9E8" opacity="0.82"/>' for x, y, r in pts
        )

    return f'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 600 600" width="600" height="600">
  <defs>
    <linearGradient id="bg" x1="0" y1="0" x2="1" y2="1">
      <stop offset="0%" stop-color="{bg1}"/>
      <stop offset="100%" stop-color="{bg2}"/>
    </linearGradient>
    <linearGradient id="liq" x1="0" y1="0" x2="1" y2="1">
      <stop offset="0%" stop-color="{liquid1}" stop-opacity="0.72"/>
      <stop offset="50%" stop-color="{liquid2}" stop-opacity="0.88"/>
      <stop offset="100%" stop-color="{liquid1}" stop-opacity="0.95"/>
    </linearGradient>
    <linearGradient id="cap" x1="0" y1="0" x2="1" y2="0">
      <stop offset="0%" stop-color="{cap1}"/>
      <stop offset="45%" stop-color="#FFF4E8"/>
      <stop offset="75%" stop-color="{cap2}"/>
      <stop offset="100%" stop-color="{cap1}"/>
    </linearGradient>
    <linearGradient id="glassShine" x1="0" y1="0" x2="1" y2="0">
      <stop offset="0%" stop-color="#FFFFFF" stop-opacity="0.65"/>
      <stop offset="22%" stop-color="#FFFFFF" stop-opacity="0.10"/>
      <stop offset="78%" stop-color="#FFFFFF" stop-opacity="0.02"/>
      <stop offset="100%" stop-color="#FFFFFF" stop-opacity="0.45"/>
    </linearGradient>
    <radialGradient id="glow" cx="50%" cy="46%" r="48%">
      <stop offset="0%" stop-color="#FFFFFF" stop-opacity="0.8"/>
      <stop offset="100%" stop-color="{bg2}" stop-opacity="0"/>
    </radialGradient>
    <filter id="softShadow" x="-25%" y="-25%" width="150%" height="150%">
      <feGaussianBlur stdDeviation="12"/>
    </filter>
    <filter id="bottleShadow" x="-20%" y="-10%" width="140%" height="130%">
      <feDropShadow dx="0" dy="18" stdDeviation="14" flood-color="#5E3C42" flood-opacity="0.16"/>
    </filter>
  </defs>

  <rect width="600" height="600" fill="url(#bg)"/>
  <circle cx="300" cy="275" r="245" fill="url(#glow)"/>

  <!-- Delicate Architectural Arch -->
  <path d="M135 520 V265 C135 155 208 88 300 88 C392 88 465 155 465 265 V520 Z" fill="{arch}" opacity="0.58"/>
  <path d="M150 520 V268 C150 168 216 104 300 104 C384 104 450 168 450 268 V520" fill="none" stroke="#FFFFFF" stroke-width="1.5" opacity="0.7"/>

  <!-- Botanical Soft Accents -->
  {petals}

  <!-- Porcelain Pedestal -->
  <ellipse cx="300" cy="522" rx="165" ry="26" fill="#D9C5BE" opacity="0.32" filter="url(#softShadow)"/>
  <path d="M120 518 Q300 500 480 518 L480 600 L120 600 Z" fill="#FBF7F4" opacity="0.92"/>
  <ellipse cx="300" cy="518" rx="180" ry="18" fill="#FFFFFF" opacity="0.88"/>
  <ellipse cx="300" cy="516" rx="74" ry="11" fill="#8D696F" opacity="0.18" filter="url(#softShadow)"/>

  <!-- Tall Delicate Body Splash Bottle -->
  <g filter="url(#bottleShadow)">
    <!-- Mist Cap -->
    <rect x="272" y="102" width="56" height="58" rx="9" fill="url(#cap)" stroke="#D9BEAA" stroke-width="1"/>
    <rect x="272" y="150" width="56" height="10" rx="2" fill="{cap2}" opacity="0.85"/>
    <!-- Neck Collar -->
    <rect x="264" y="160" width="72" height="18" rx="4" fill="url(#cap)"/>
    <!-- Dip Tube inside -->
    <path d="M300 178 L300 492 Q300 502 310 506" fill="none" stroke="#FFFFFF" stroke-width="2.5" opacity="0.55"/>

    <!-- Bottle Outer Glass Silhouette -->
    <path d="M266 178 C242 186 226 206 226 232 V492 C226 510 240 520 258 520 H342 C360 520 374 510 374 492 V232 C374 206 358 186 334 178 Z"
          fill="#FFFFFF" fill-opacity="0.42" stroke="#FFFFFF" stroke-width="2.2"/>

    <!-- Liquid Fill -->
    <path d="M233 238 Q300 229 367 238 V490 C367 504 356 512 342 512 H258 C244 512 233 504 233 490 Z"
          fill="url(#liq)"/>
    <!-- Liquid Meniscus Highlight -->
    <ellipse cx="300" cy="238" rx="67" ry="6.5" fill="#FFFFFF" opacity="0.46"/>

    {shimmer_dots}

    <!-- Thick Glass Bottom Base -->
    <path d="M233 492 C233 506 244 513 258 513 H342 C356 513 367 506 367 492 V502 C367 513 356 520 342 520 H258 C244 520 233 513 233 502 Z"
          fill="#FFFFFF" opacity="0.62"/>

    <!-- Glass Reflections -->
    <path d="M235 225 V496" stroke="#FFFFFF" stroke-width="8" stroke-linecap="round" opacity="0.45"/>
    <path d="M249 235 V485" stroke="#FFFFFF" stroke-width="2.5" stroke-linecap="round" opacity="0.35"/>
    <path d="M362 228 V492" stroke="#FFFFFF" stroke-width="5" stroke-linecap="round" opacity="0.32"/>
    <path d="M266 178 C242 186 226 206 226 232 V492 C226 510 240 520 258 520 H342 C360 520 374 510 374 492 V232 C374 206 358 186 334 178 Z"
          fill="url(#glassShine)"/>

    <!-- Minimalist Luxury Label -->
    <rect x="242" y="290" width="116" height="148" rx="8" fill="#FFFDFB" fill-opacity="0.93" stroke="{accent}" stroke-width="1.2"/>
    <rect x="247" y="295" width="106" height="138" rx="5" fill="none" stroke="{accent}" stroke-width="0.6" opacity="0.55"/>
    <text x="300" y="328" text-anchor="middle" font-family="Georgia, 'Times New Roman', serif" font-size="22" letter-spacing="4" fill="#3A282D">A&amp;M</text>
    <line x1="274" y1="338" x2="326" y2="338" stroke="{accent}" stroke-width="0.9"/>
    <text x="300" y="356" text-anchor="middle" font-family="sans-serif" font-size="7.5" letter-spacing="2.4" fill="#8C7177">BODY SPLASH</text>
    <text x="300" y="384" text-anchor="middle" font-family="Georgia, serif" font-size="12.5" font-style="italic" fill="#3A282D">{title}</text>
    <text x="300" y="401" text-anchor="middle" font-family="Georgia, serif" font-size="11" fill="#6E575D">{subtitle}</text>
    <text x="300" y="424" text-anchor="middle" font-family="sans-serif" font-size="7.5" letter-spacing="1.6" fill="#A0858B">200 ML • BRUMA</text>
  </g>
</svg>'''


def parfum_bottle_svg(
    bg1: str,
    bg2: str,
    arch: str,
    liquid1: str,
    liquid2: str,
    cap_style: str,
    accent: str,
    title: str,
    subtitle: str,
    petals: str = "",
    dark_label: bool = False,
) -> str:
    label_bg = "#2F2427" if dark_label else "#FFFDFB"
    label_text = "#F8EFE9" if dark_label else "#352429"
    label_sub = "#D8BFA8" if dark_label else "#7C646B"

    if cap_style == "sphere":
        cap_markup = '''
        <rect x="282" y="176" width="36" height="24" rx="4" fill="url(#gold)"/>
        <circle cx="300" cy="144" r="34" fill="#FFFDFB" fill-opacity="0.82" stroke="#E4CBB8" stroke-width="1.5"/>
        <ellipse cx="288" cy="130" rx="11" ry="7" transform="rotate(-25 288 130)" fill="#FFFFFF" opacity="0.8"/>
        '''
    elif cap_style == "ribbon":
        cap_markup = '''
        <rect x="280" y="172" width="40" height="28" rx="4" fill="url(#gold)"/>
        <rect x="272" y="128" width="56" height="44" rx="12" fill="url(#gold)" stroke="#DFC0A8" stroke-width="1"/>
        <path d="M278 190 Q242 180 236 200 Q254 204 280 194 Z" fill="#C98993" opacity="0.9"/>
        <path d="M322 190 Q358 180 364 200 Q346 204 320 194 Z" fill="#C98993" opacity="0.9"/>
        <path d="M294 194 Q282 228 272 248 L284 252 Q294 226 300 196 Z" fill="#B87A82" opacity="0.88"/>
        <path d="M306 194 Q318 228 328 248 L316 252 Q306 226 300 196 Z" fill="#B87A82" opacity="0.88"/>
        <circle cx="300" cy="193" r="6" fill="#D59BA4"/>
        '''
    else:
        cap_markup = '''
        <rect x="282" y="178" width="36" height="22" rx="3" fill="url(#gold)"/>
        <rect x="266" y="118" width="68" height="60" rx="7" fill="url(#gold)" stroke="#D4B597" stroke-width="1"/>
        <line x1="266" y1="168" x2="334" y2="168" stroke="#FFFFFF" stroke-width="1" opacity="0.5"/>
        '''

    return f'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 600 600" width="600" height="600">
  <defs>
    <linearGradient id="bg" x1="0" y1="0" x2="1" y2="1">
      <stop offset="0%" stop-color="{bg1}"/>
      <stop offset="100%" stop-color="{bg2}"/>
    </linearGradient>
    <linearGradient id="liq" x1="0" y1="0" x2="1" y2="1">
      <stop offset="0%" stop-color="{liquid1}" stop-opacity="0.78"/>
      <stop offset="55%" stop-color="{liquid2}" stop-opacity="0.92"/>
      <stop offset="100%" stop-color="{liquid1}" stop-opacity="0.96"/>
    </linearGradient>
    <linearGradient id="gold" x1="0" y1="0" x2="1" y2="0">
      <stop offset="0%" stop-color="#C8A280"/>
      <stop offset="45%" stop-color="#FFF2E2"/>
      <stop offset="80%" stop-color="#B98D68"/>
      <stop offset="100%" stop-color="#D7B595"/>
    </linearGradient>
    <filter id="softShadow" x="-25%" y="-25%" width="150%" height="150%">
      <feGaussianBlur stdDeviation="12"/>
    </filter>
    <filter id="flaconShadow" x="-20%" y="-10%" width="140%" height="130%">
      <feDropShadow dx="0" dy="20" stdDeviation="16" flood-color="#4A2E34" flood-opacity="0.18"/>
    </filter>
  </defs>

  <rect width="600" height="600" fill="url(#bg)"/>
  <circle cx="300" cy="290" r="230" fill="#FFFFFF" opacity="0.45"/>
  <path d="M125 520 V260 C125 152 204 86 300 86 C396 86 475 152 475 260 V520 Z" fill="{arch}" opacity="0.55"/>

  {petals}

  <!-- Stone Plinth -->
  <path d="M105 516 Q300 498 495 516 L495 600 L105 600 Z" fill="#FAF5F1"/>
  <ellipse cx="300" cy="516" rx="195" ry="18" fill="#FFFFFF" opacity="0.88"/>
  <ellipse cx="300" cy="515" rx="108" ry="13" fill="#6F4C52" opacity="0.18" filter="url(#softShadow)"/>

  <!-- Crystal Eau de Parfum Flacon -->
  <g filter="url(#flaconShadow)">
    {cap_markup}

    <!-- Outer Thick Glass Flacon -->
    <rect x="192" y="200" width="216" height="314" rx="28" fill="#FFFFFF" fill-opacity="0.48" stroke="#FFFFFF" stroke-width="2.5"/>
    <!-- Inner Crystal Facet -->
    <rect x="206" y="214" width="188" height="274" rx="20" fill="url(#liq)"/>
    <!-- Liquid Surface Shine -->
    <path d="M214 236 Q300 227 386 236" fill="none" stroke="#FFFFFF" stroke-width="3" opacity="0.55"/>

    <!-- Thick Crystal Bottom Base -->
    <rect x="202" y="476" width="196" height="30" rx="14" fill="#FFFFFF" opacity="0.55"/>

    <!-- Specular Edge Facets -->
    <path d="M204 226 V484" stroke="#FFFFFF" stroke-width="9" stroke-linecap="round" opacity="0.48"/>
    <path d="M394 226 V484" stroke="#FFFFFF" stroke-width="5" stroke-linecap="round" opacity="0.34"/>

    <!-- Embossed Perfumery Label -->
    <rect x="228" y="276" width="144" height="156" rx="10" fill="{label_bg}" fill-opacity="0.95" stroke="{accent}" stroke-width="1.3"/>
    <rect x="234" y="282" width="132" height="144" rx="7" fill="none" stroke="{accent}" stroke-width="0.65" opacity="0.6"/>
    <text x="300" y="316" text-anchor="middle" font-family="Georgia, serif" font-size="25" letter-spacing="5" fill="{label_text}">A&amp;M</text>
    <line x1="266" y1="328" x2="334" y2="328" stroke="{accent}" stroke-width="0.9"/>
    <text x="300" y="346" text-anchor="middle" font-family="sans-serif" font-size="8" letter-spacing="2.6" fill="{label_sub}">EAU DE PARFUM</text>
    <text x="300" y="376" text-anchor="middle" font-family="Georgia, serif" font-size="14" font-style="italic" fill="{label_text}">{title}</text>
    <text x="300" y="394" text-anchor="middle" font-family="Georgia, serif" font-size="11.5" fill="{label_sub}">{subtitle}</text>
    <text x="300" y="416" text-anchor="middle" font-family="sans-serif" font-size="7.5" letter-spacing="1.8" fill="{label_sub}">50 ML • ALTA FIXAÇÃO</text>
  </g>
</svg>'''


# 1. Hero Banner (16:9 Wide Editorial)
save_svg(
    "hero-banner.svg",
    '''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1440 760" width="1440" height="760">
  <defs>
    <linearGradient id="hbg" x1="0" y1="0" x2="1" y2="1">
      <stop offset="0%" stop-color="#FCF7F4"/>
      <stop offset="48%" stop-color="#F7EAEB"/>
      <stop offset="100%" stop-color="#EFE0DF"/>
    </linearGradient>
    <radialGradient id="sunGlow" cx="72%" cy="32%" r="48%">
      <stop offset="0%" stop-color="#FFFDFB" stop-opacity="0.95"/>
      <stop offset="60%" stop-color="#FBE8E6" stop-opacity="0.4"/>
      <stop offset="100%" stop-color="#EFE0DF" stop-opacity="0"/>
    </radialGradient>
    <linearGradient id="roseGold" x1="0" y1="0" x2="1" y2="0">
      <stop offset="0%" stop-color="#C8A086"/>
      <stop offset="45%" stop-color="#FFF3E7"/>
      <stop offset="80%" stop-color="#BA8B74"/>
      <stop offset="100%" stop-color="#D7B39B"/>
    </linearGradient>
    <linearGradient id="silk" x1="0" y1="0" x2="1" y2="1">
      <stop offset="0%" stop-color="#FFFFFF" stop-opacity="0.72"/>
      <stop offset="50%" stop-color="#F6DFE2" stop-opacity="0.58"/>
      <stop offset="100%" stop-color="#EED2D5" stop-opacity="0.75"/>
    </linearGradient>
    <filter id="blurSoft" x="-20%" y="-20%" width="140%" height="140%">
      <feGaussianBlur stdDeviation="16"/>
    </filter>
    <filter id="objShadow" x="-20%" y="-10%" width="140%" height="130%">
      <feDropShadow dx="0" dy="22" stdDeviation="16" flood-color="#5B3940" flood-opacity="0.16"/>
    </filter>
  </defs>

  <rect width="1440" height="760" fill="url(#hbg)"/>
  <rect width="1440" height="760" fill="url(#sunGlow)"/>

  <!-- Flowing Silk Drapes -->
  <path d="M-40 590 Q320 470 690 560 T1480 480 L1480 760 L-40 760 Z" fill="url(#silk)"/>
  <path d="M520 760 C680 610 920 570 1160 615 C1290 638 1390 590 1480 555 L1480 760 Z" fill="#FFFDFB" opacity="0.82"/>

  <!-- Delicate Architectural Arches on Right -->
  <path d="M775 630 V240 C775 118 872 42 992 42 C1112 42 1210 118 1210 240 V630 Z" fill="#FBF5F2" opacity="0.76"/>
  <path d="M792 630 V245 C792 135 882 60 992 60 C1102 60 1192 135 1192 245 V630" fill="none" stroke="#FFFFFF" stroke-width="2" opacity="0.85"/>
  <path d="M1070 650 V310 C1070 215 1142 152 1235 152 C1328 152 1400 215 1400 310 V650 Z" fill="#F4E2E4" opacity="0.58"/>

  <!-- Floating Delicate Petals & Golden Mist -->
  <g opacity="0.75">
    <ellipse cx="755" cy="185" rx="22" ry="11" transform="rotate(-32 755 185)" fill="#E7B8C0"/>
    <ellipse cx="1270" cy="175" rx="26" ry="12" transform="rotate(24 1270 175)" fill="#E9C0C6"/>
    <ellipse cx="835" cy="540" rx="24" ry="11" transform="rotate(18 835 540)" fill="#DFABB4"/>
    <ellipse cx="1245" cy="575" rx="28" ry="12" transform="rotate(-22 1245 575)" fill="#E5B3BC"/>
    <circle cx="842" cy="240" r="3.5" fill="#D4AF85"/>
    <circle cx="1172" cy="215" r="4" fill="#D4AF85"/>
    <circle cx="1220" cy="310" r="2.8" fill="#FFFFFF"/>
    <circle cx="790" cy="355" r="3" fill="#D4AF85"/>
    <circle cx="1065" cy="145" r="3.2" fill="#FFFFFF"/>
  </g>

  <!-- Travertine Stone Plinths -->
  <ellipse cx="1015" cy="635" rx="290" ry="34" fill="#8C676E" opacity="0.14" filter="url(#blurSoft)"/>
  <rect x="745" y="592" width="540" height="58" rx="26" fill="#F9F2EC" stroke="#FFFFFF" stroke-width="2"/>
  <rect x="860" y="544" width="275" height="62" rx="20" fill="#FFFDFB" stroke="#EFE1D8" stroke-width="1.5"/>

  <!-- LEFT BOTTLE: Body Splash Pêssego Champagne -->
  <g transform="translate(745, 225) scale(0.68)" filter="url(#objShadow)">
    <rect x="112" y="18" width="54" height="54" rx="8" fill="url(#roseGold)"/>
    <rect x="104" y="72" width="70" height="16" rx="4" fill="url(#roseGold)"/>
    <path d="M106 88 C82 96 68 115 68 140 V415 C68 432 82 442 100 442 H178 C196 442 210 432 210 415 V140 C210 115 196 96 172 88 Z" fill="#FFFFFF" fill-opacity="0.45" stroke="#FFFFFF" stroke-width="2.5"/>
    <path d="M76 146 Q139 138 202 146 V412 C202 426 192 434 178 434 H100 C86 434 76 426 76 412 Z" fill="#F2C8B6" fill-opacity="0.82"/>
    <rect x="86" y="210" width="106" height="130" rx="8" fill="#FFFDFB" fill-opacity="0.94" stroke="#D3AE8B" stroke-width="1.2"/>
    <text x="139" y="250" text-anchor="middle" font-family="Georgia, serif" font-size="22" letter-spacing="4" fill="#3B292E">A&amp;M</text>
    <text x="139" y="274" text-anchor="middle" font-family="sans-serif" font-size="8" letter-spacing="2" fill="#8D7177">BODY SPLASH</text>
    <text x="139" y="304" text-anchor="middle" font-family="Georgia, serif" font-size="13" font-style="italic" fill="#3B292E">Pêssego Glow</text>
    <path d="M84 140 V412" stroke="#FFFFFF" stroke-width="8" stroke-linecap="round" opacity="0.48"/>
  </g>

  <!-- RIGHT BOTTLE: Body Splash Frutas Vermelhas -->
  <g transform="translate(1070, 245) scale(0.66)" filter="url(#objShadow)">
    <rect x="112" y="18" width="54" height="54" rx="8" fill="url(#roseGold)"/>
    <rect x="104" y="72" width="70" height="16" rx="4" fill="url(#roseGold)"/>
    <path d="M106 88 C82 96 68 115 68 140 V415 C68 432 82 442 100 442 H178 C196 442 210 432 210 415 V140 C210 115 196 96 172 88 Z" fill="#FFFFFF" fill-opacity="0.45" stroke="#FFFFFF" stroke-width="2.5"/>
    <path d="M76 146 Q139 138 202 146 V412 C202 426 192 434 178 434 H100 C86 434 76 426 76 412 Z" fill="#DF9BA7" fill-opacity="0.82"/>
    <rect x="86" y="210" width="106" height="130" rx="8" fill="#FFFDFB" fill-opacity="0.94" stroke="#C58892" stroke-width="1.2"/>
    <text x="139" y="250" text-anchor="middle" font-family="Georgia, serif" font-size="22" letter-spacing="4" fill="#3B292E">A&amp;M</text>
    <text x="139" y="274" text-anchor="middle" font-family="sans-serif" font-size="8" letter-spacing="2" fill="#8D7177">BODY SPLASH</text>
    <text x="139" y="304" text-anchor="middle" font-family="Georgia, serif" font-size="12.5" font-style="italic" fill="#3B292E">Frutas Vermelhas</text>
    <path d="M84 140 V412" stroke="#FFFFFF" stroke-width="8" stroke-linecap="round" opacity="0.48"/>
  </g>

  <!-- CENTER HERO BOTTLE: Crystal Eau de Parfum Flor de Cerejeira -->
  <g transform="translate(868, 175) scale(0.92)" filter="url(#objShadow)">
    <rect x="122" y="88" width="36" height="24" rx="4" fill="url(#roseGold)"/>
    <circle cx="140" cy="54" r="35" fill="#FFFDFB" fill-opacity="0.86" stroke="#E2C7B5" stroke-width="1.6"/>
    <ellipse cx="128" cy="40" rx="12" ry="7" transform="rotate(-24 128 40)" fill="#FFFFFF" opacity="0.88"/>
    <rect x="34" y="112" width="212" height="296" rx="28" fill="#FFFFFF" fill-opacity="0.52" stroke="#FFFFFF" stroke-width="2.6"/>
    <rect x="48" y="126" width="184" height="256" rx="20" fill="#ECC0C8" fill-opacity="0.78"/>
    <rect x="44" y="368" width="192" height="30" rx="14" fill="#FFFFFF" opacity="0.58"/>
    <path d="M48 142 V372" stroke="#FFFFFF" stroke-width="9" stroke-linecap="round" opacity="0.52"/>
    <rect x="68" y="184" width="144" height="152" rx="10" fill="#FFFDFB" fill-opacity="0.96" stroke="#C9A27E" stroke-width="1.3"/>
    <rect x="74" y="190" width="132" height="140" rx="7" fill="none" stroke="#C9A27E" stroke-width="0.6" opacity="0.65"/>
    <text x="140" y="226" text-anchor="middle" font-family="Georgia, serif" font-size="26" letter-spacing="5" fill="#322126">A&amp;M</text>
    <line x1="106" y1="238" x2="174" y2="238" stroke="#C9A27E" stroke-width="1"/>
    <text x="140" y="256" text-anchor="middle" font-family="sans-serif" font-size="8.5" letter-spacing="2.6" fill="#8B7076">EAU DE PARFUM</text>
    <text x="140" y="286" text-anchor="middle" font-family="Georgia, serif" font-size="14.5" font-style="italic" fill="#322126">Flor de Cerejeira</text>
    <text x="140" y="314" text-anchor="middle" font-family="sans-serif" font-size="7.5" letter-spacing="1.8" fill="#9E848A">COSMÉTICOS • 50 ML</text>
  </g>
</svg>'''
)

# 2. Body Splash Baunilha & Cashmere
save_svg(
    "prod-baunilha.svg",
    splash_bottle_svg(
        bg1="#FDF8F2", bg2="#F3E5D8", arch="#FBF3EA",
        liquid1="#EBD2B4", liquid2="#DFBC94",
        cap1="#C9A27E", cap2="#B68B66", accent="#C9A27E",
        title="Baunilha", subtitle="&amp; Cashmere",
        shimmer=True,
        petals='''
        <g opacity="0.72">
          <ellipse cx="165" cy="485" rx="34" ry="16" transform="rotate(-22 165 485)" fill="#FFFDF8" stroke="#E3CEB6" stroke-width="1.2"/>
          <ellipse cx="188" cy="462" rx="28" ry="14" transform="rotate(28 188 462)" fill="#FFFDF8" stroke="#E3CEB6" stroke-width="1.2"/>
          <circle cx="176" cy="475" r="7" fill="#D9AF7A"/>
          <path d="M405 495 Q448 455 478 482" fill="none" stroke="#9B7553" stroke-width="5" stroke-linecap="round" opacity="0.6"/>
          <path d="M415 505 Q455 478 485 496" fill="none" stroke="#856143" stroke-width="4" stroke-linecap="round" opacity="0.5"/>
        </g>'''
    ),
)

# 3. Body Splash Frutas Vermelhas & Chantilly
save_svg(
    "prod-frutas-vermelhas.svg",
    splash_bottle_svg(
        bg1="#FDF6F7", bg2="#F5DFE3", arch="#FBECEF",
        liquid1="#E89FAD", liquid2="#D87D90",
        cap1="#D09B9E", cap2="#B77B82", accent="#C67F8B",
        title="Frutas Vermelhas", subtitle="&amp; Chantilly",
        shimmer=False,
        petals='''
        <g opacity="0.82">
          <circle cx="168" cy="492" r="14" fill="#D66A7D"/>
          <circle cx="182" cy="496" r="12" fill="#C45368"/>
          <circle cx="175" cy="480" r="11" fill="#E17E8F"/>
          <path d="M164 470 Q176 458 188 470" fill="none" stroke="#7E9B7D" stroke-width="3" stroke-linecap="round"/>
          <ellipse cx="436" cy="475" rx="26" ry="13" transform="rotate(-28 436 475)" fill="#EBB4BF"/>
          <ellipse cx="458" cy="494" rx="22" ry="10" transform="rotate(18 458 494)" fill="#F3C7D0"/>
        </g>'''
    ),
)

# 4. Body Splash Pêssego & Champagne Glow
save_svg(
    "prod-pessego-champagne.svg",
    splash_bottle_svg(
        bg1="#FFF9F4", bg2="#F8E3D5", arch="#FDF1E8",
        liquid1="#F5C7AD", liquid2="#E8AD8E",
        cap1="#D7AE86", cap2="#BE9168", accent="#D2A27A",
        title="Pêssego", subtitle="&amp; Champagne Glow",
        shimmer=True,
        petals='''
        <g opacity="0.8">
          <circle cx="445" cy="478" r="24" fill="#F5BFA5"/>
          <circle cx="437" cy="470" r="10" fill="#FFE6D6" opacity="0.6"/>
          <circle cx="162" cy="215" r="5" fill="#F2D0A4"/>
          <circle cx="178" cy="240" r="3" fill="#FFFFFF"/>
          <circle cx="438" cy="225" r="4.5" fill="#F2D0A4"/>
          <circle cx="422" cy="255" r="3" fill="#FFFFFF"/>
        </g>'''
    ),
)

# 5. Body Splash Brisa de Algodão & Peônia
save_svg(
    "prod-algodao.svg",
    splash_bottle_svg(
        bg1="#FAFBFD", bg2="#EAEFF4", arch="#F4F7FA",
        liquid1="#DCE7EE", liquid2="#C8D9E4",
        cap1="#D9C7BE", cap2="#C2ABA0", accent="#9EB2BF",
        title="Brisa de Algodão", subtitle="&amp; Peônia",
        shimmer=False,
        petals='''
        <g opacity="0.85">
          <circle cx="168" cy="485" r="18" fill="#FFFFFF" stroke="#E0E7EC" stroke-width="1.2"/>
          <circle cx="186" cy="476" r="16" fill="#FFFFFF" stroke="#E0E7EC" stroke-width="1.2"/>
          <circle cx="182" cy="494" r="15" fill="#FFFFFF" stroke="#E0E7EC" stroke-width="1.2"/>
          <ellipse cx="442" cy="484" rx="28" ry="14" transform="rotate(-18 442 484)" fill="#F3D8DE"/>
        </g>'''
    ),
)

# 6. Eau de Parfum Flor de Cerejeira & Rosa
save_svg(
    "prod-flor-cerejeira.svg",
    parfum_bottle_svg(
        bg1="#FDF7F8", bg2="#F4E2E6", arch="#FBF0F2",
        liquid1="#F0C2CC", liquid2="#E2A4B2",
        cap_style="sphere", accent="#C9A27E",
        title="Flor de Cerejeira", subtitle="&amp; Rosa Damascena",
        petals='''
        <g opacity="0.78">
          <path d="M72 175 Q165 205 225 162" fill="none" stroke="#B6949B" stroke-width="2.5" stroke-linecap="round"/>
          <circle cx="145" cy="176" r="13" fill="#F8D2DB"/>
          <circle cx="160" cy="164" r="11" fill="#FBE1E7"/>
          <circle cx="152" cy="172" r="4" fill="#D59A78"/>
          <ellipse cx="465" cy="478" rx="26" ry="12" transform="rotate(-24 465 478)" fill="#F2C6D0"/>
          <ellipse cx="132" cy="488" rx="24" ry="11" transform="rotate(20 132 488)" fill="#F6D4DC"/>
        </g>'''
    ),
)

# 7. Eau de Parfum Âmbar Veludo & Baunilha
save_svg(
    "prod-amadeirado-chic.svg",
    parfum_bottle_svg(
        bg1="#FAF5EF", bg2="#ECE0D3", arch="#F7EFE7",
        liquid1="#DFB88C", liquid2="#C89362",
        cap_style="square", accent="#C69D73",
        title="Âmbar Veludo", subtitle="&amp; Baunilha Bourbon",
        petals='''
        <g opacity="0.58">
          <path d="M460 510 Q450 360 510 230" fill="none" stroke="#B8997B" stroke-width="2.2"/>
          <ellipse cx="478" cy="315" rx="22" ry="9" transform="rotate(-35 478 315)" fill="#DEC7B0"/>
          <ellipse cx="462" cy="370" rx="24" ry="10" transform="rotate(28 462 370)" fill="#E4D1BE"/>
        </g>'''
    ),
)

# 8. Eau de Parfum Doce Encanto Gourmand
save_svg(
    "prod-doce-encanto.svg",
    parfum_bottle_svg(
        bg1="#FCF6F5", bg2="#F2DFE0", arch="#F9ECEB",
        liquid1="#EAB5B9", liquid2="#D88E96",
        cap_style="ribbon", accent="#C7988A",
        title="Doce Encanto", subtitle="Pralinê &amp; Jasmim",
        petals='''
        <g opacity="0.72">
          <ellipse cx="145" cy="488" rx="28" ry="12" transform="rotate(-15 145 488)" fill="#EABAC1"/>
          <ellipse cx="462" cy="486" rx="24" ry="11" transform="rotate(22 462 486)" fill="#F1CCD1"/>
        </g>'''
    ),
)

# 9. Eau de Parfum Cedro & Bergamota Noir
save_svg(
    "prod-cedro-noir.svg",
    parfum_bottle_svg(
        bg1="#F6F3F0", bg2="#E4DDD6", arch="#EFEAE4",
        liquid1="#B8A394", liquid2="#8D7669",
        cap_style="square", accent="#C8A882",
        title="Cedro &amp; Bergamota", subtitle="Noir Edition",
        dark_label=True,
        petals='''
        <g opacity="0.45">
          <path d="M105 510 Q135 370 95 240" fill="none" stroke="#9C8B7E" stroke-width="2"/>
          <ellipse cx="118" cy="335" rx="22" ry="8" transform="rotate(30 118 335)" fill="#CFC3B8"/>
        </g>'''
    ),
)

# 10. Creme Hidratante Seda de Rosas & Karité
save_svg(
    "prod-hidratante.svg",
    '''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 600 600" width="600" height="600">
  <defs>
    <linearGradient id="bg" x1="0" y1="0" x2="1" y2="1">
      <stop offset="0%" stop-color="#FDF8F7"/>
      <stop offset="100%" stop-color="#F2E2E3"/>
    </linearGradient>
    <linearGradient id="jar" x1="0" y1="0" x2="1" y2="0">
      <stop offset="0%" stop-color="#F3D8DC"/>
      <stop offset="35%" stop-color="#FFF7F8"/>
      <stop offset="75%" stop-color="#EBC8CE"/>
      <stop offset="100%" stop-color="#F6DFE3"/>
    </linearGradient>
    <linearGradient id="lid" x1="0" y1="0" x2="1" y2="0">
      <stop offset="0%" stop-color="#C8A280"/>
      <stop offset="45%" stop-color="#FFF2E3"/>
      <stop offset="85%" stop-color="#B98D68"/>
      <stop offset="100%" stop-color="#D4B293"/>
    </linearGradient>
    <filter id="sh" x="-20%" y="-10%" width="140%" height="135%">
      <feDropShadow dx="0" dy="18" stdDeviation="14" flood-color="#5B3B42" flood-opacity="0.16"/>
    </filter>
  </defs>
  <rect width="600" height="600" fill="url(#bg)"/>
  <path d="M125 520 V265 C125 155 205 90 300 90 C395 90 475 155 475 265 V520 Z" fill="#FBF2F3" opacity="0.72"/>
  <path d="M105 516 Q300 498 495 516 L495 600 L105 600 Z" fill="#FFFDFB"/>

  <!-- Delicate Cream Swirl Accent -->
  <path d="M118 486 Q155 456 202 478 Q170 506 118 486 Z" fill="#FFFDFB" stroke="#EFE1E2" stroke-width="1.5"/>
  <ellipse cx="458" cy="482" rx="28" ry="13" transform="rotate(-22 458 482)" fill="#EBBAC4" opacity="0.8"/>

  <!-- Luxury Frosted Body Cream Jar -->
  <g filter="url(#sh)">
    <rect x="176" y="246" width="248" height="46" rx="14" fill="url(#lid)" stroke="#DFC3AC" stroke-width="1.2"/>
    <path d="M168 292 H432 V458 C432 492 406 514 372 514 H228 C194 514 168 492 168 458 Z" fill="url(#jar)" stroke="#FFFFFF" stroke-width="2.5"/>
    <rect x="208" y="330" width="184" height="126" rx="10" fill="#FFFDFB" fill-opacity="0.95" stroke="#C9A27E" stroke-width="1.2"/>
    <text x="300" y="366" text-anchor="middle" font-family="Georgia, serif" font-size="24" letter-spacing="4.5" fill="#362429">A&amp;M</text>
    <line x1="266" y1="376" x2="334" y2="376" stroke="#C9A27E" stroke-width="0.9"/>
    <text x="300" y="394" text-anchor="middle" font-family="sans-serif" font-size="8" letter-spacing="2.4" fill="#8C7177">CREME HIDRATANTE</text>
    <text x="300" y="420" text-anchor="middle" font-family="Georgia, serif" font-size="14" font-style="italic" fill="#362429">Seda de Rosas &amp; Karité</text>
    <text x="300" y="442" text-anchor="middle" font-family="sans-serif" font-size="7.5" letter-spacing="1.6" fill="#9D8389">250 G • TOQUE AVELUDADO</text>
  </g>
</svg>'''
)

# 11. Óleo Corporal Iluminador Flor de Baunilha
save_svg(
    "prod-oleo-glow.svg",
    '''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 600 600" width="600" height="600">
  <defs>
    <linearGradient id="bg" x1="0" y1="0" x2="1" y2="1">
      <stop offset="0%" stop-color="#FEF9F2"/>
      <stop offset="100%" stop-color="#F4E3CE"/>
    </linearGradient>
    <linearGradient id="oil" x1="0" y1="0" x2="1" y2="1">
      <stop offset="0%" stop-color="#F2D19C" stop-opacity="0.78"/>
      <stop offset="55%" stop-color="#E2B16E" stop-opacity="0.92"/>
      <stop offset="100%" stop-color="#CFA060" stop-opacity="0.96"/>
    </linearGradient>
    <linearGradient id="gold" x1="0" y1="0" x2="1" y2="0">
      <stop offset="0%" stop-color="#C9A077"/>
      <stop offset="48%" stop-color="#FFF5E6"/>
      <stop offset="100%" stop-color="#BD9268"/>
    </linearGradient>
    <filter id="sh" x="-20%" y="-10%" width="140%" height="135%">
      <feDropShadow dx="0" dy="18" stdDeviation="14" flood-color="#5E4229" flood-opacity="0.18"/>
    </filter>
  </defs>
  <rect width="600" height="600" fill="url(#bg)"/>
  <path d="M135 520 V260 C135 152 208 86 300 86 C392 86 465 152 465 260 V520 Z" fill="#FFF7EC" opacity="0.76"/>
  <path d="M110 516 Q300 498 490 516 L490 600 L110 600 Z" fill="#FFFDFB"/>

  <g filter="url(#sh)">
    <!-- Dropper Bulb & Collar -->
    <rect x="282" y="96" width="36" height="58" rx="18" fill="#FFFDFB" stroke="#E2CBB5" stroke-width="1.5"/>
    <rect x="266" y="150" width="68" height="32" rx="6" fill="url(#gold)"/>
    <!-- Pipette Tube -->
    <rect x="296" y="182" width="8" height="260" rx="4" fill="#FFFFFF" opacity="0.48"/>
    <!-- Oil Bottle -->
    <path d="M268 182 C232 194 214 224 214 260 V482 C214 504 232 518 254 518 H346 C368 518 386 504 386 482 V260 C386 224 368 194 332 182 Z" fill="#FFFFFF" fill-opacity="0.48" stroke="#FFFFFF" stroke-width="2.4"/>
    <path d="M223 266 Q300 256 377 266 V480 C377 498 364 508 346 508 H254 C236 508 223 498 223 480 Z" fill="url(#oil)"/>
    <!-- Shimmer Particles -->
    <circle cx="255" cy="312" r="2.4" fill="#FFFDF5" opacity="0.88"/>
    <circle cx="338" cy="336" r="2.2" fill="#FFFDF5" opacity="0.88"/>
    <circle cx="272" cy="456" r="2.5" fill="#FFFDF5" opacity="0.85"/>
    <circle cx="326" cy="468" r="2" fill="#FFFDF5" opacity="0.85"/>
    <path d="M228 256 V482" stroke="#FFFFFF" stroke-width="8" stroke-linecap="round" opacity="0.46"/>
    <!-- Label -->
    <rect x="236" y="314" width="128" height="132" rx="8" fill="#FFFDFB" fill-opacity="0.95" stroke="#C9A27E" stroke-width="1.2"/>
    <text x="300" y="348" text-anchor="middle" font-family="Georgia, serif" font-size="22" letter-spacing="4" fill="#3B2921">A&amp;M</text>
    <line x1="270" y1="358" x2="330" y2="358" stroke="#C9A27E" stroke-width="0.9"/>
    <text x="300" y="375" text-anchor="middle" font-family="sans-serif" font-size="7.5" letter-spacing="2.2" fill="#8C7160">ÓLEO ILUMINADOR</text>
    <text x="300" y="402" text-anchor="middle" font-family="Georgia, serif" font-size="13" font-style="italic" fill="#3B2921">Flor de Baunilha</text>
    <text x="300" y="428" text-anchor="middle" font-family="sans-serif" font-size="7.5" letter-spacing="1.6" fill="#9E8473">120 ML • GLOW</text>
  </g>
</svg>'''
)

# 12. Kit Presente Encanto A&M
save_svg(
    "prod-kit-presente.svg",
    '''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 600 600" width="600" height="600">
  <defs>
    <linearGradient id="bg" x1="0" y1="0" x2="1" y2="1">
      <stop offset="0%" stop-color="#FDF7F6"/>
      <stop offset="100%" stop-color="#F2DFE1"/>
    </linearGradient>
    <linearGradient id="gold" x1="0" y1="0" x2="1" y2="0">
      <stop offset="0%" stop-color="#C8A27E"/>
      <stop offset="50%" stop-color="#FFF2E3"/>
      <stop offset="100%" stop-color="#BC916B"/>
    </linearGradient>
    <filter id="sh" x="-20%" y="-10%" width="140%" height="135%">
      <feDropShadow dx="0" dy="18" stdDeviation="15" flood-color="#5C3B43" flood-opacity="0.16"/>
    </filter>
  </defs>
  <rect width="600" height="600" fill="url(#bg)"/>
  <circle cx="300" cy="285" r="235" fill="#FFFFFF" opacity="0.45"/>
  <path d="M90 524 Q300 506 510 524 L510 600 L90 600 Z" fill="#FFFDFB"/>

  <!-- Luxury Blush Rigid Gift Box -->
  <g filter="url(#sh)">
    <!-- Back Open Lid -->
    <rect x="116" y="136" width="368" height="215" rx="18" fill="#F8ECEE" stroke="#E8D1D5" stroke-width="2"/>
    <rect x="130" y="150" width="340" height="190" rx="12" fill="#FFFDFB"/>
    <text x="300" y="196" text-anchor="middle" font-family="Georgia, serif" font-size="24" letter-spacing="6" fill="#3B292E">A&amp;M</text>
    <text x="300" y="216" text-anchor="middle" font-family="sans-serif" font-size="8.5" letter-spacing="3" fill="#9A7E84">COSMÉTICOS • EDIÇÃO PRESENTE</text>

    <!-- Inside Product 1: Body Splash -->
    <rect x="174" y="228" width="26" height="26" rx="4" fill="url(#gold)"/>
    <rect x="158" y="254" width="58" height="142" rx="12" fill="#E9B2BD" stroke="#FFFFFF" stroke-width="2"/>
    <rect x="166" y="286" width="42" height="58" rx="4" fill="#FFFDFB"/>
    <text x="187" y="318" text-anchor="middle" font-family="Georgia, serif" font-size="11" fill="#3B292E">A&amp;M</text>

    <!-- Inside Product 2: Mini Parfum -->
    <circle cx="300" cy="248" r="16" fill="#FFFDFB" stroke="#DFC5B4" stroke-width="1.5"/>
    <rect x="260" y="264" width="80" height="132" rx="14" fill="#F0C7D0" stroke="#FFFFFF" stroke-width="2"/>
    <rect x="272" y="294" width="56" height="62" rx="5" fill="#FFFDFB"/>
    <text x="300" y="328" text-anchor="middle" font-family="Georgia, serif" font-size="13" fill="#3B292E">A&amp;M</text>

    <!-- Inside Product 3: Hand Cream Tube -->
    <rect x="395" y="242" width="26" height="20" rx="4" fill="url(#gold)"/>
    <path d="M380 262 H436 L444 396 H372 Z" fill="#F6E5E7" stroke="#FFFFFF" stroke-width="2"/>
    <text x="408" y="328" text-anchor="middle" font-family="Georgia, serif" font-size="11" fill="#3B292E">A&amp;M</text>

    <!-- Front Box Base -->
    <rect x="108" y="362" width="384" height="156" rx="16" fill="#F5E4E7" stroke="#E6CFD3" stroke-width="2"/>
    <!-- Satin Dusty-Rose Ribbon -->
    <rect x="282" y="362" width="36" height="156" fill="#C48590"/>
    <rect x="108" y="424" width="384" height="28" fill="#C48590"/>
    <!-- Delicate Satin Bow -->
    <path d="M300 436 Q248 394 236 426 Q256 446 300 438 Z" fill="#B5737F"/>
    <path d="M300 436 Q352 394 364 426 Q344 446 300 438 Z" fill="#B5737F"/>
    <circle cx="300" cy="437" r="11" fill="#D59BA5"/>
  </g>
</svg>'''
)

# 13. Trio Body Splash A&M
save_svg(
    "prod-trio-splash.svg",
    '''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 600 600" width="600" height="600">
  <defs>
    <linearGradient id="bg" x1="0" y1="0" x2="1" y2="1">
      <stop offset="0%" stop-color="#FDF8F6"/>
      <stop offset="100%" stop-color="#F2E2E0"/>
    </linearGradient>
    <linearGradient id="gold" x1="0" y1="0" x2="1" y2="0">
      <stop offset="0%" stop-color="#C8A27E"/>
      <stop offset="50%" stop-color="#FFF2E3"/>
      <stop offset="100%" stop-color="#BC916B"/>
    </linearGradient>
    <filter id="sh" x="-20%" y="-10%" width="140%" height="135%">
      <feDropShadow dx="0" dy="16" stdDeviation="12" flood-color="#5C3B43" flood-opacity="0.16"/>
    </filter>
  </defs>
  <rect width="600" height="600" fill="url(#bg)"/>
  <path d="M110 520 V260 C110 148 195 84 300 84 C405 84 490 148 490 260 V520 Z" fill="#FBF2F0" opacity="0.72"/>
  <path d="M90 520 Q300 502 510 520 L510 600 L90 600 Z" fill="#FFFDFB"/>

  <!-- Left Splash: Baunilha -->
  <g transform="translate(115, 195) scale(0.76)" filter="url(#sh)">
    <rect x="52" y="18" width="46" height="44" rx="8" fill="url(#gold)"/>
    <rect x="44" y="62" width="62" height="14" rx="4" fill="url(#gold)"/>
    <rect x="24" y="76" width="102" height="330" rx="22" fill="#E7C8A6" fill-opacity="0.88" stroke="#FFFFFF" stroke-width="2.5"/>
    <rect x="38" y="168" width="74" height="114" rx="7" fill="#FFFDFB" fill-opacity="0.95" stroke="#C9A27E"/>
    <text x="75" y="210" text-anchor="middle" font-family="Georgia, serif" font-size="18" letter-spacing="3" fill="#3B292E">A&amp;M</text>
    <text x="75" y="242" text-anchor="middle" font-family="Georgia, serif" font-size="11" font-style="italic" fill="#3B292E">Baunilha</text>
  </g>

  <!-- Right Splash: Pêssego -->
  <g transform="translate(370, 195) scale(0.76)" filter="url(#sh)">
    <rect x="52" y="18" width="46" height="44" rx="8" fill="url(#gold)"/>
    <rect x="44" y="62" width="62" height="14" rx="4" fill="url(#gold)"/>
    <rect x="24" y="76" width="102" height="330" rx="22" fill="#F3BEAA" fill-opacity="0.88" stroke="#FFFFFF" stroke-width="2.5"/>
    <rect x="38" y="168" width="74" height="114" rx="7" fill="#FFFDFB" fill-opacity="0.95" stroke="#C9A27E"/>
    <text x="75" y="210" text-anchor="middle" font-family="Georgia, serif" font-size="18" letter-spacing="3" fill="#3B292E">A&amp;M</text>
    <text x="75" y="242" text-anchor="middle" font-family="Georgia, serif" font-size="11" font-style="italic" fill="#3B292E">Pêssego</text>
  </g>

  <!-- Center Splash: Frutas Vermelhas -->
  <g transform="translate(232, 152) scale(0.9)" filter="url(#sh)">
    <rect x="52" y="18" width="46" height="44" rx="8" fill="url(#gold)"/>
    <rect x="44" y="62" width="62" height="14" rx="4" fill="url(#gold)"/>
    <rect x="24" y="76" width="102" height="330" rx="22" fill="#E395A5" fill-opacity="0.9" stroke="#FFFFFF" stroke-width="2.5"/>
    <rect x="38" y="168" width="74" height="114" rx="7" fill="#FFFDFB" fill-opacity="0.96" stroke="#C67F8B"/>
    <text x="75" y="210" text-anchor="middle" font-family="Georgia, serif" font-size="19" letter-spacing="3" fill="#3B292E">A&amp;M</text>
    <text x="75" y="238" text-anchor="middle" font-family="Georgia, serif" font-size="10.5" font-style="italic" fill="#3B292E">Frutas</text>
    <text x="75" y="253" text-anchor="middle" font-family="Georgia, serif" font-size="10.5" font-style="italic" fill="#3B292E">Vermelhas</text>
  </g>
</svg>'''
)

print("Generated 13 bespoke editorial SVG artworks in:", OUT_DIR)

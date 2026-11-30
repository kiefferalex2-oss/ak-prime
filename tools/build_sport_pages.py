"""Génère les pages sport et pôles d'AK PRIME.

Pages produites : /handball/, /sports-de-combat/, /preparation-physique/, /coaching-sportif/, /preparation-mentale/.
Usage : python3 tools/build_sport_pages.py  (depuis la racine du dépôt)

Les gabarits sont dans tools/templates/ (anciennes versions des pages pôles) : ils gardent l'en-tête,
les offres de chaque pôle, les outils et le pied de page. Ne jamais les remplacer par les pages générées.
"""
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TEMPLATES = ROOT / "tools" / "templates"
BILAN = "../bilan-offert/"


def section(html, start_marker, end_marker):
    i = html.index(start_marker)
    j = html.index(end_marker, i)
    return i, j


def replace_between(html, start_marker, end_marker, new):
    i, j = section(html, start_marker, end_marker)
    return html[:i] + new + html[j:]


def tiles(items):
    return "\n".join(
        f'<article class="tile"><span class="tile-index">0{n} / {k}</span><h3>{t}</h3><p>{p}</p></article>'
        for n, (k, t, p) in enumerate(items, 1)
    )


def process(items):
    return "\n".join(f"<li><strong>{t}</strong><p>{p}</p></li>" for t, p in items)


def faq(items):
    return "\n".join(f"<details><summary>{q}</summary><p>{a}</p></details>" for q, a in items)


ICONS = {
    "bolt": '<path d="M13 2 4 14h7l-1 8 9-12h-7z"/>',
    "shield": '<path d="M12 3 4 6v6c0 5 3.5 8 8 9 4.5-1 8-4 8-9V6z"/><path d="m9 12 2 2 4-4"/>',
    "pulse": '<path d="M3 12h4l2-6 4 12 2-6h6"/>',
    "target": '<circle cx="12" cy="12" r="9"/><circle cx="12" cy="12" r="5"/><circle cx="12" cy="12" r="1.5"/>',
    "timer": '<circle cx="12" cy="13" r="8"/><path d="M12 9v4l2.5 2.5M9 2h6"/>',
    "home": '<path d="M3 11 12 4l9 7"/><path d="M5 10v10h14V10"/><path d="M10 20v-6h4v6"/>',
    "calendar": '<rect x="3" y="5" width="18" height="16" rx="2"/><path d="M3 10h18M8 3v4M16 3v4"/><path d="m9 15 2 2 4-4"/>',
    "eye": '<path d="M2 12s3.5-7 10-7 10 7 10 7-3.5 7-10 7S2 12 2 12z"/><circle cx="12" cy="12" r="3"/>',
    "wind": '<path d="M3 8h11a3 3 0 1 0-3-3"/><path d="M3 12h16a3 3 0 1 1-3 3"/><path d="M3 16h7"/>',
    "spark": '<path d="M12 3v4M12 17v4M3 12h4M17 12h4M5.6 5.6l2.8 2.8M15.6 15.6l2.8 2.8M5.6 18.4l2.8-2.8M15.6 8.4l2.8-2.8"/>',
    "mountain": '<path d="m3 20 6-10 4 6 3-4 5 8z"/><path d="m9 10 1.5-2.5L12 10"/>',
    "loop": '<path d="M4 12a8 8 0 0 1 14-5.3L20 9"/><path d="M20 4v5h-5"/><path d="M20 12a8 8 0 0 1-14 5.3L4 15"/><path d="M4 20v-5h5"/>',
}


def icon(name):
    return ('<svg viewBox="0 0 24 24" width="26" height="26" fill="none" stroke="currentColor" stroke-width="1.9" '
            'stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">' + ICONS[name] + '</svg>')


def rich_sections(cfg):
    stats = "".join(f'<div class="sp-stat"><strong>{a}</strong><span>{b}</span></div>' for a, b in cfg["stats"])
    quals = "".join(
        f'<article class="sp-qual"><span class="sp-qual-icon">{icon(i)}</span><h3>{t}</h3><p>{d}</p></article>'
        for i, t, d in cfg["qualities"])
    n = len(cfg["week"])
    legend_items = cfg.get("legend") or [("club", "Séance de club"), ("prep", "Prépa AK PRIME"), ("key", cfg["week_key"]), ("rest", "Récupération")]
    legend = "".join(f'<span class="{k}">{l}</span>' for k, l in legend_items)
    week = "".join(
        f'<li class="sp-day {k}"><span class="sp-day-name">{d}</span><span class="sp-day-chip">{l}</span><small>{n}</small></li>'
        for d, l, k, n in cfg["week"])
    return f'''<section class="sp-stats" aria-label="AK PRIME en bref"><div class="shell sp-stats-inner">{stats}</div></section>
<section class="section section-dark sp-quals-section" id="qualites">
  <div class="shell">
    <div class="section-heading"><span class="kicker">{cfg.get('qual_kicker', 'CE QU’ON TRAVAILLE')}</span><h2>{cfg['qual_h2']}</h2><p>{cfg['qual_p']}</p></div>
    <div class="sp-quals">{quals}</div>
  </div>
</section>
<section class="section section-light sp-week-section" id="semaine-type">
  <div class="shell">
    <div class="section-heading"><span class="kicker">{cfg.get('week_kicker', 'EXEMPLE DE SEMAINE TYPE')}</span><h2>{cfg['week_h2']}</h2><p>{cfg['week_p']}</p></div>
    <ol class="sp-week" style="--sp-days:{n}">{week}</ol>
    <div class="sp-legend">{legend}</div>
    <p class="callout-line">{cfg.get('week_note', 'Exemple indicatif : votre semaine est construite selon votre calendrier, votre niveau et votre formule.')}</p>
  </div>
</section>
'''


def build(cfg):
    html = (TEMPLATES / (cfg.get("template", "preparation-physique") + ".html")).read_text(encoding="utf-8")
    tpl_url = f"https://akprime.fr/{cfg.get('template', 'preparation-physique')}/"
    url = f"https://akprime.fr/{cfg['slug']}/"

    # --- En-tête : title, description, canonical, Open Graph, données structurées
    html = re.sub(r"<title>.*?</title>", f"<title>{cfg['title']}</title>", html, count=1)
    html = html.replace(tpl_url, url)
    html = re.sub(r'(<meta name="description" content=")[^"]*', r"\g<1>" + cfg["description"], html)
    html = re.sub(r'(<meta property="og:title" content=")[^"]*', r"\g<1>" + cfg["title"], html)
    html = re.sub(r'(<meta property="og:description" content=")[^"]*', r"\g<1>" + cfg["description"], html)
    parent = cfg.get("parent", ("Préparation physique", "preparation-physique"))
    crumbs = [("AK PRIME", "https://akprime.fr/")]
    if parent:
        crumbs.append((parent[0], f"https://akprime.fr/{parent[1]}/"))
    crumbs.append((cfg["crumb"], url))
    crumb_html = '<a href="../">AK PRIME</a><span aria-hidden="true">/</span>'
    if parent:
        crumb_html += f'<a href="../{parent[1]}/">{parent[0]}</a><span aria-hidden="true">/</span>'
    crumb_html += f"<span>{cfg['crumb']}</span>"
    ld = {
        "@context": "https://schema.org",
        "@graph": [
            {"@type": "WebPage", "@id": url + "#page", "url": url, "name": cfg["title"],
             "description": cfg["description"], "inLanguage": "fr-FR",
             "isPartOf": {"@id": "https://akprime.fr/#site"}, "about": {"@id": url + "#service"}},
            {"@type": "Service", "@id": url + "#service", "name": cfg["service_name"],
             "serviceType": cfg["service_type"], "description": cfg["description"], "url": url,
             "availableLanguage": "fr", "provider": {"@id": "https://akprime.fr/#organisation"},
             "areaServed": {"@type": "Country", "name": "France"}},
            {"@type": "BreadcrumbList", "itemListElement": [
                {"@type": "ListItem", "position": i, "name": name, "item": item}
                for i, (name, item) in enumerate(crumbs, 1)]},
            {"@type": "FAQPage", "mainEntity": [
                {"@type": "Question", "name": q, "acceptedAnswer": {"@type": "Answer", "text": a}}
                for q, a in cfg["faq"]]},
        ],
    }
    html = re.sub(r'<script type="application/ld\+json">.*?</script>',
                  '<script type="application/ld+json">' + json.dumps(ld, ensure_ascii=False) + "</script>",
                  html, count=1, flags=re.S)

    # --- Héros
    hero = f'''<section class="hero" aria-labelledby="main-title">
  <div class="shell hero-grid">
    <div class="hero-copy">
      <div class="breadcrumb">{crumb_html}</div>
      <span class="eyebrow">{cfg['eyebrow']}</span>
      <h1 id="main-title">{cfg['h1']}<span>{cfg['h1_span']}</span></h1>
      <p class="hero-lede">{cfg['lede']}</p>
      <div class="cta-row"><a class="btn btn-primary" href="{BILAN}">Réserver mon bilan offert <span aria-hidden="true">↗</span></a><a class="btn btn-outline" href="#offres">Voir les formules</a></div>
      <p class="hero-note">{cfg['hero_note']}</p>
    </div>
    <div class="sp-hero-media">
      <div class="sp-frame {cfg.get('frame_class','')}"{cfg.get('frame_style','')}>{cfg['hero_media']}</div>
      <div class="sp-float"><span class="tag">{cfg['art_tag']}</span><strong>{cfg['art_text']}</strong></div>
    </div>
  </div>
</section>
'''
    html = replace_between(html, '<section class="hero"', '<div class="trust-strip"', hero)

    trust = '<div class="trust-strip" aria-label="Les références d’AK PRIME"><div class="shell trust-inner">\n' + "\n".join(
        f'<div class="trust-item"><strong>{s}</strong><span>{t}</span></div>' for s, t in cfg["trust"]) + "\n</div></div>\n"
    html = replace_between(html, '<div class="trust-strip"', '<section class="section section-light" id="pour-qui">', trust)
    html = html.replace('<section class="section section-light" id="pour-qui">', rich_sections(cfg) + '<section class="section section-light" id="pour-qui">', 1)
    html = html.replace('<link rel="stylesheet" href="../akp-ga4-consent.css?v=1">', '<link rel="stylesheet" href="../akp-ga4-consent.css?v=1">\n<link rel="stylesheet" href="../assets/akp-sport.css?v=10">', 1)

    pour_qui = f'''<section class="section section-light" id="pour-qui">
  <div class="shell">
    <div class="section-heading"><span class="kicker">{cfg.get('who_kicker', 'À QUI S’ADRESSE CET ACCOMPAGNEMENT ?')}</span><h2>{cfg['who_h2']}</h2><p>{cfg['who_p']}</p></div>
    <div class="tile-grid">{tiles(cfg['tiles'])}</div>
    <p class="callout-line">Une démarche personnalisée, jamais une promesse de résultat identique pour tous.</p>
  </div>
</section>
'''
    html = replace_between(html, '<section class="section section-light" id="pour-qui">', '<section class="section section-dark" id="methode">', pour_qui)

    methode = f'''<section class="section section-dark" id="methode">
  <div class="shell">
    <div class="section-heading"><span class="kicker">LA MÉTHODE AK PRIME</span><h2>{cfg['method_h2']}</h2><p>{cfg['method_p']}</p></div>
    <ol class="process">{process(cfg['process'])}</ol>
  </div>
</section>
'''
    html = replace_between(html, '<section class="section section-dark" id="methode">', '<section class="section section-muted" id="coach">', methode)

    html = re.sub(r'(<span class="kicker">LE COACH · FONDATEUR AK PRIME</span><h2>Alex Kieffer</h2><p>).*?(</p>)',
                  lambda m: m.group(1) + cfg["coach"] + m.group(2), html, count=1, flags=re.S)

    html = html.replace(
        '<p class="offer-note">',
        f'<p class="offer-note"><strong style="color:#fff">Vous hésitez entre deux formules ?</strong> Le <a href="{BILAN}">bilan découverte offert de 20 min</a> sert justement à choisir ensemble, sans engagement. ',
        1)

    if cfg.get('gallery'):
        html = html.replace('<section class="section section-muted" id="coach">', cfg['gallery'] + '<section class="section section-muted" id="coach">', 1)

    faq_block = f'''<section class="section section-light" id="faq" style="padding-top:12px">
  <div class="shell">
    <div class="section-heading"><span class="kicker">QUESTIONS FRÉQUENTES</span><h2>{cfg['faq_h2']}</h2><p>{cfg.get('faq_p', 'Les réponses aux questions que se posent le plus souvent les sportifs avant de commencer.')}</p></div>
    <div class="faq-list">{faq(cfg['faq'])}</div>
  </div>
</section>
'''
    html = replace_between(html, '<section class="section section-light" id="faq"', '<section class="final-cta">', faq_block)

    final = f'''<section class="final-cta">
  <div class="shell final-inner"><div><span class="kicker">BILAN DÉCOUVERTE OFFERT · 20 MIN</span><h2>{cfg['final_h2']}</h2><p>{cfg['final_p']}</p></div><div class="cta-row"><a class="btn btn-primary" href="{BILAN}">Réserver mon créneau <span aria-hidden="true">↗</span></a><a class="btn btn-outline" href="#offres">Comparer les formules</a></div></div>
</section>
'''
    html = replace_between(html, '<section class="final-cta">', "</main>", final)

    html = re.sub(r'(<div class="other-poles" aria-label="Découvrir les autres pôles AK PRIME">).*?(</div>)',
                  lambda m: m.group(1) + cfg["other_links"] + m.group(2), html, count=1, flags=re.S)

    out = ROOT / cfg["slug"] / "index.html"
    out.parent.mkdir(exist_ok=True)
    out.write_text(html, encoding="utf-8")
    print("écrit", out.relative_to(ROOT), len(html), "octets")


HANDBALL = {
    "slug": "handball",
    "crumb": "Handball",
    "title": "Préparateur physique handball à distance | AK PRIME",
    "description": "Préparation physique handball à distance : explosivité, vitesse, prévention des blessures et retour au jeu. Programme individualisé autour de vos entraînements et matchs, par un préparateur diplômé STAPS.",
    "service_name": "Préparation physique handball à distance",
    "service_type": "Préparation physique individualisée pour handballeurs et handballeuses",
    "eyebrow": "HANDBALL · PRÉPARATION PHYSIQUE À DISTANCE",
    "h1": "Préparation physique handball.",
    "h1_span": "Plus explosif, plus solide, toute la saison.",
    "lede": "Duels, appuis, sprints répétés, tirs en suspension : le handball sollicite énormément le corps. AK PRIME construit votre préparation autour de vos entraînements de club, de vos matchs et de votre poste, pour progresser sans vous cramer.",
    "hero_note": "Expérience en handball à Palente Besançon (niveau national) · Master STAPS · 100 % à distance",
    "hero_media": '<img src="../assets/media/palente-victoire-salle.webp" alt="Les joueuses et le staff de Palente Besançon Handball célèbrent une victoire devant la banderole Besançon terre de handball" width="1180" height="1000" fetchpriority="high" decoding="async">',
    "gallery": '''<section class="section section-dark sp-gallery-section" id="victoires">
  <div class="shell">
    <div class="section-heading"><span class="kicker">NOS VICTOIRES</span><h2>Une saison invaincue, puis la N2.</h2><p>Avec Palente Besançon Handball, en préparation physique puis aussi en préparation mentale.</p></div>
    <div class="sp-gallery two">
      <figure><img src="../assets/media/palente-victoire-25-23.webp" alt="Les joueuses de Palente Besançon Handball célèbrent une victoire 25-23 devant le but" width="1080" height="880" loading="lazy" decoding="async"><figcaption>Victoire 25-23</figcaption></figure>
      <figure><img src="../assets/media/palente-victoire.webp" alt="L’équipe de Palente Besançon Handball réunie après un match" width="840" height="660" loading="lazy" decoding="async"><figcaption>Le groupe après le match</figcaption></figure>
    </div>
  </div>
</section>
''',
    "frame_class": "wide",
    "stats": [("Master 2", "STAPS · entraînement et performance"), ("N2", "montée invaincue avec Palente"), ("100 %", "à distance, partout en France"), ("20 min", "bilan découverte offert")],
    "qual_h2": "Les qualités qui font la différence sur un terrain de hand.",
    "qual_p": "Chaque programme part de votre poste et de vos besoins : on travaille ce qui vous fera gagner des duels, pas des kilos sur une machine.",
    "qualities": [
        ("bolt", "Explosivité", "Détente, premiers appuis, puissance de tir en suspension."),
        ("timer", "Vitesse et répétition", "Sprints courts répétés, replis défensifs, montées de balle."),
        ("shield", "Solidité dans les duels", "Force, gainage et contacts pour encaisser et gagner les un-contre-un."),
        ("loop", "Changements de direction", "Appuis, freinages et relances, en sécurité pour les genoux et les chevilles."),
        ("pulse", "Tenir toute la saison", "Gestion de la charge entre club, matchs et prépa, pour arriver frais le week-end."),
        ("target", "Retour de blessure", "Réathlétisation progressive jusqu’aux exigences du terrain, en lien avec votre kiné."),
    ],
    "week_h2": "Votre prépa s’organise autour du club, pas l’inverse.",
    "week_p": "Les séances AK PRIME se placent là où elles vous font progresser sans vous fatiguer avant le match.",
    "week_key": "Match",
    "week": [
        ("Lun", "Récup", "rest", "Mobilité, récupération active"),
        ("Mar", "Club", "club", "Entraînement collectif"),
        ("Mer", "Force", "prep", "Force et puissance, 45 min"),
        ("Jeu", "Club", "club", "Entraînement collectif"),
        ("Ven", "Activation", "prep", "Vitesse et activation, 20 min"),
        ("Sam", "Match", "key", "Le jour J"),
        ("Dim", "Repos", "rest", "Repos complet"),
    ],
    "art_tag": "VICTOIRE · PALENTE",
    "art_text": "Palente Besançon Handball : montée en N2 sans perdre un match.",
    "trust": [
        ("Palente Besançon Handball", "Prépa physique et mentale · montée en N2 sans perdre un match"),
        ("Championnes de France UNSS 2026", "Section handball Stendhal"),
        ("Master STAPS", "Entraînement et optimisation de la performance"),
    ],
    "who_h2": "Vous jouez en club et voulez passer un cap.",
    "who_p": "Nationale, prénationale ou championnat régional : l’entraînement collectif ne laisse pas toujours le temps de travailler votre physique de façon individualisée. C’est là qu’AK PRIME intervient, en complément de votre coach.",
    "tiles": [
        ("OBJECTIF", "Gagner en explosivité", "Détente, vitesse sur les premiers appuis, puissance de tir et engagement dans les duels."),
        ("OBJECTIF", "Tenir toute la saison", "Gérer la charge entre entraînements et matchs pour rester performant jusqu’aux derniers matchs."),
        ("OBJECTIF", "Revenir après une blessure", "Réathlétisation progressive après une blessure (genou, cheville, épaule), en lien avec les indications de votre kiné ou de votre médecin."),
    ],
    "method_h2": "Une préparation pensée pour le hand.<br>Pas un programme de salle générique.",
    "method_p": "Chaque cycle tient compte de votre poste, de votre calendrier de matchs et de vos séances de club. L’objectif : arriver frais le week-end et progresser semaine après semaine.",
    "process": [
        ("Comprendre", "Poste, niveau, volume d’entraînement en club, historique de blessures, objectifs de la saison."),
        ("Évaluer", "Tests réalisables à distance selon votre matériel : sauts, vitesse, force, lorsque c’est pertinent."),
        ("Planifier", "Séances placées autour des entraînements et des matchs, avec des cycles adaptés à la saison et à la trêve."),
        ("Suivre", "Retours après chaque séance et suivi de la fatigue pour éviter la surcharge."),
        ("Adapter", "Ajustements selon les matchs, la fatigue et les retests, avec analyse vidéo selon la formule."),
    ],
    "coach": "Diplômé d’un Master STAPS en entraînement et optimisation de la performance sportive, Alex Kieffer a notamment travaillé en handball à Palente Besançon (montée en N2 sans perdre un match) et avec la section handball Stendhal, championne de France UNSS 2026. Il a aussi assuré la préparation physique de l’équipe pro féminine de football de Thonon Évian Grand Genève (Seconde Ligue) et de boxeurs jusqu’au niveau pro.",
    "faq_h2": "Préparation physique handball : vos questions.",
    "faq": [
        ("Je m’entraîne déjà 3 fois par semaine en club, est-ce que je peux en faire plus ?", "Oui, si c’est bien dosé. Le programme est construit autour de vos séances de club et de vos matchs : le volume, l’intensité et le placement des séances sont choisis pour vous faire progresser sans ajouter de fatigue inutile avant le week-end."),
        ("Mon club a déjà un entraîneur, à quoi servez-vous ?", "AK PRIME vient en complément de votre entraîneur, pas à sa place. Le coach du club gère la tactique, la technique et le collectif ; la préparation physique individualisée travaille vos besoins à vous : explosivité, appuis, gainage, prévention des blessures."),
        ("Je reviens d’une blessure (genou, cheville, épaule), est-ce adapté ?", "Oui, la formule Performance & Réathlétisation est prévue pour ça : reprise progressive, réathlétisation et retour aux exigences du terrain. Le coaching ne remplace pas la rééducation : les indications de votre kiné ou de votre médecin sont prises en compte."),
        ("De quel matériel ai-je besoin ?", "Le programme s’adapte à ce que vous avez : salle de musculation, matériel du club ou simple matériel à la maison. Les séances sont construites en fonction de vos moyens réels."),
        ("Comment ça se passe à distance ?", "Vos séances sont sur l’application Optitrainer, vous faites vos retours après chaque séance, et nous faisons le point en visio selon votre formule. Vous pouvez envoyer des vidéos pour une analyse technique."),
        ("Combien ça coûte ?", "Les formules Performance démarrent à 99 € par mois, avec un engagement minimum de 3 mois pour laisser le temps à la progression. Le bilan découverte de 20 minutes est offert et sans engagement."),
    ],
    "final_h2": "Parlons de votre saison.",
    "final_p": "20 minutes en visio pour faire le point sur votre niveau, vos objectifs et la formule la plus adaptée. Gratuit et sans engagement.",
    "other_links": '<a href="../sports-de-combat/">Sports de combat <span aria-hidden="true">↗</span></a><a href="../preparation-physique/">Préparation physique <span aria-hidden="true">↗</span></a><a href="../coaching-sportif/">Forme &amp; Santé <span aria-hidden="true">↗</span></a><a href="../preparation-mentale/">Préparation mentale <span aria-hidden="true">↗</span></a>',
}

COMBAT = {
    "slug": "sports-de-combat",
    "crumb": "Sports de combat",
    "title": "Préparation physique boxe et sports de combat à distance | AK PRIME",
    "description": "Préparation physique pour la boxe et les sports de combat, à distance : puissance de frappe, explosivité, cardio sur les rounds et récupération. Programme individualisé autour de vos entraînements et de vos combats.",
    "service_name": "Préparation physique boxe et sports de combat à distance",
    "service_type": "Préparation physique individualisée pour boxeurs et combattants",
    "eyebrow": "BOXE & SPORTS DE COMBAT · À DISTANCE",
    "h1": "Préparation physique boxe et sports de combat.",
    "h1_span": "Frapper plus fort, tenir plus longtemps.",
    "lede": "Puissance, vitesse de bras, jeu de jambes, cardio sur les rounds, récupération entre les combats : AK PRIME construit votre préparation physique autour de vos séances de club et de votre calendrier de combats, en complément de votre coach.",
    "hero_note": "Boxeurs accompagnés jusqu’au niveau pro au Corona Boxe · Master STAPS · 100 % à distance",
    "hero_media": '<video src="../assets/media/boxe-battle-ropes.mp4" poster="../assets/media/boxe-battle-ropes.webp" autoplay muted loop playsinline preload="metadata" aria-label="Boxeur pendant un exercice de battle ropes en préparation physique"></video>',
    "stats": [("Pro", "boxeurs accompagnés jusqu’au niveau pro"), ("Master 2", "STAPS · entraînement et performance"), ("100 %", "à distance, partout en France"), ("20 min", "bilan découverte offert")],
    "qual_h2": "Le physique qui fait la différence dans le ring.",
    "qual_p": "La préparation sert votre boxe : plus de puissance, plus de cardio, sans vous alourdir ni vous fatiguer avant vos séances techniques.",
    "qualities": [
        ("bolt", "Puissance de frappe", "Transfert de force des jambes aux poings, explosivité des enchaînements."),
        ("pulse", "Cardio sur les rounds", "Capacité à répéter les efforts intenses sur toute la durée du combat."),
        ("loop", "Jeu de jambes", "Appuis, déplacements et changements de rythme rapides et économes."),
        ("shield", "Solidité", "Gainage, cou, épaules : encaisser et rester stable sous la pression."),
        ("timer", "Pic de forme le jour J", "Une montée en puissance planifiée jusqu’au combat, puis un affûtage."),
        ("target", "Récupération", "Charge ajustée selon votre fatigue, vos sparrings et votre sommeil."),
    ],
    "week_h2": "Votre prépa s’organise autour de la salle, pas l’inverse.",
    "week_p": "Les séances AK PRIME complètent vos entraînements de boxe et se placent pour ne pas gêner vos sparrings.",
    "week_key": "Sparring",
    "week": [
        ("Lun", "Boxe", "club", "Technique en salle"),
        ("Mar", "Force", "prep", "Force et puissance, 45 min"),
        ("Mer", "Sparring", "key", "Mise de gants"),
        ("Jeu", "Récup", "rest", "Mobilité, récupération active"),
        ("Ven", "Boxe", "club", "Technique en salle"),
        ("Sam", "Cardio", "prep", "Intervalles sur la durée des rounds"),
        ("Dim", "Repos", "rest", "Repos complet"),
    ],
    "gallery": '''<section class="section section-dark sp-gallery-section" id="en-seance">
  <div class="shell">
    <div class="section-heading"><span class="kicker">EN SÉANCE</span><h2>Sur le terrain, avec des boxeurs.</h2><p>Extraits de séances de préparation physique en salle de boxe.</p></div>
    <div class="sp-gallery">
      <figure><video src="../assets/media/boxe-coaching-echelle.mp4" poster="../assets/media/boxe-coaching-echelle.webp" autoplay muted loop playsinline preload="none" aria-label="Alex Kieffer coache un boxeur sur une échelle de rythme"></video><figcaption>Jeu de jambes : échelle de rythme</figcaption></figure>
      <figure><video src="../assets/media/boxe-medecine-ball-genoux.mp4" poster="../assets/media/boxe-medecine-ball-genoux.webp" autoplay muted loop playsinline preload="none" aria-label="Lancer de médecine-ball à genoux"></video><figcaption>Puissance : médecine-ball à genoux</figcaption></figure>
      <figure><video src="../assets/media/boxe-medecine-ball.mp4" poster="../assets/media/boxe-medecine-ball.webp" autoplay muted loop playsinline preload="none" aria-label="Lancer de médecine-ball contre le mur"></video><figcaption>Explosivité : lancers contre le mur</figcaption></figure>
      <figure><video src="../assets/media/boxe-gainage.mp4" poster="../assets/media/boxe-gainage.webp" autoplay muted loop playsinline preload="none" aria-label="Exercice de gainage dynamique"></video><figcaption>Gainage et solidité</figcaption></figure>
      <figure><video src="../assets/media/boxe-battle-ropes.mp4" poster="../assets/media/boxe-battle-ropes.webp" autoplay muted loop playsinline preload="none" aria-label="Exercice de battle ropes"></video><figcaption>Cardio : battle ropes</figcaption></figure>
    </div>
  </div>
</section>
''',
    "art_tag": "BOXE · COMBAT",
    "art_text": "Votre style. Votre prochain combat. Votre progression.",
    "trust": [
        ("Corona Boxe", "Prépa physique · boxeurs jusqu’au niveau pro"),
        ("Encadrement technique", "Boxe et haltérophilie"),
        ("Master STAPS", "Entraînement et optimisation de la performance"),
    ],
    "who_h2": "Vous combattez et voulez franchir un cap.",
    "who_p": "Boxe anglaise, kick, muay thaï, MMA ou autre sport de combat : votre coach a déjà beaucoup à gérer avec la technique et la préparation des combats. AK PRIME s’occupe de votre physique, en lien avec lui.",
    "tiles": [
        ("OBJECTIF", "Plus de puissance", "Puissance de frappe, explosivité des enchaînements et vitesse de bras, travaillées de façon ciblée."),
        ("OBJECTIF", "Tenir tous les rounds", "Un cardio et une capacité à répéter les efforts intenses construits pour la durée réelle de vos combats."),
        ("OBJECTIF", "Arriver frais au combat", "Une charge d’entraînement planifiée jusqu’au jour J, avec une récupération pensée entre les échéances."),
    ],
    "method_h2": "Une préparation construite pour le combat.<br>Pas un programme de musculation classique.",
    "method_p": "Chaque cycle tient compte de votre discipline, de vos séances de club et de la date de vos prochains combats. Le physique est préparé pour servir votre boxe, pas pour la gêner.",
    "process": [
        ("Comprendre", "Discipline, niveau, catégorie, volume d’entraînement, date des prochains combats et objectifs."),
        ("Évaluer", "Tests réalisables à distance selon votre matériel : force, explosivité, capacité à répéter les efforts."),
        ("Planifier", "Cycles organisés autour de vos séances de club et de votre calendrier, avec une montée en puissance vers le combat."),
        ("Suivre", "Retours après chaque séance et suivi de la fatigue pour éviter le surentraînement avant l’échéance."),
        ("Adapter", "Ajustements selon vos sensations, vos retests et votre calendrier, avec analyse vidéo selon la formule."),
    ],
    "coach": "Diplômé d’un Master STAPS en entraînement et optimisation de la performance sportive, Alex Kieffer a assuré la préparation physique de boxeurs jusqu’au niveau pro au Corona Boxe, et l’encadrement technique en boxe et en haltérophilie. Il a aussi préparé physiquement l’équipe pro féminine de football de Thonon Évian Grand Genève (Seconde Ligue) et travaillé en handball au niveau national.",
    "faq_h2": "Préparation physique en sports de combat : vos questions.",
    "faq": [
        ("Mon coach s’occupe déjà de ma préparation, à quoi servez-vous ?", "AK PRIME vient en complément de votre coach, pas à sa place. En boxe, le coach a déjà énormément à gérer avec la technique et les combats : la préparation physique individualisée travaille vos besoins à vous, comme la puissance, le jeu de jambes ou la récupération, en lien avec lui."),
        ("C’est adapté à la boxe anglaise uniquement ?", "Non. La méthode s’adapte aux sports de pieds-poings et de combat : boxe anglaise, kick-boxing, muay thaï, MMA… Les exigences de votre discipline et la durée de vos rounds sont prises en compte dans la programmation."),
        ("Est-ce que je vais perdre en vitesse si je fais de la musculation ?", "Pas si c’est bien construit. La préparation vise la force utile au combat : puissance, explosivité et solidité, sans alourdir vos déplacements ni vous fatiguer avant vos séances de boxe."),
        ("Et la gestion du poids avant une pesée ?", "La préparation physique tient compte de votre catégorie et de votre calendrier. Les formules Premium incluent un budget calorique et des macros, sans menus ; AK PRIME ne propose pas de prise en charge diététique ou médicale."),
        ("Comment ça se passe à distance ?", "Vos séances sont sur l’application Optitrainer, vous faites vos retours après chaque séance, et nous faisons le point en visio selon votre formule. Vous pouvez envoyer des vidéos pour une analyse des mouvements."),
        ("Combien ça coûte ?", "Les formules Performance démarrent à 99 € par mois, avec un engagement minimum de 3 mois pour laisser le temps à la progression. Le bilan découverte de 20 minutes est offert et sans engagement."),
    ],
    "final_h2": "Parlons de votre prochain combat.",
    "final_p": "20 minutes en visio pour faire le point sur votre niveau, vos objectifs et la formule la plus adaptée. Gratuit et sans engagement.",
    "other_links": '<a href="../handball/">Handball <span aria-hidden="true">↗</span></a><a href="../preparation-physique/">Préparation physique <span aria-hidden="true">↗</span></a><a href="../coaching-sportif/">Forme &amp; Santé <span aria-hidden="true">↗</span></a><a href="../preparation-mentale/">Préparation mentale <span aria-hidden="true">↗</span></a>',
}


PHYSIQUE = {
    "slug": "preparation-physique",
    "template": "preparation-physique",
    "parent": None,
    "crumb": "Préparation physique",
    "title": "Préparateur physique à distance | Suivi sportif – AK PRIME",
    "description": "Préparateur physique à distance diplômé STAPS : programme individualisé, tests, suivi de charge et retests, construits autour de votre sport, de vos entraînements et de vos compétitions.",
    "service_name": "Préparation physique à distance",
    "service_type": "Préparation physique individualisée pour sportifs",
    "eyebrow": "PERFORMANCE · PRÉPARATION PHYSIQUE À DISTANCE",
    "h1": "Préparateur physique à distance.",
    "h1_span": "Votre sport, votre saison, votre programme.",
    "lede": "Force, explosivité, vitesse, endurance spécifique et prévention des blessures : AK PRIME construit votre préparation autour de votre sport, de vos entraînements et de votre calendrier de compétition, avec des tests pour mesurer vos progrès.",
    "hero_note": "Handball national, football Seconde Ligue, boxe jusqu’au niveau pro · Master STAPS · 100 % à distance",
    "hero_media": '<video src="../assets/media/boxe-coaching-echelle.mp4" poster="../assets/media/boxe-coaching-echelle.webp" autoplay muted loop playsinline preload="metadata" aria-label="Alex Kieffer coache un boxeur sur une échelle de rythme"></video>',
    "art_tag": "SUR LE TERRAIN",
    "art_text": "Des séances construites pour les exigences de votre sport.",
    "stats": [("N2", "montée invaincue avec Palente"), ("Pro", "boxeurs accompagnés jusqu’au niveau pro"), ("Seconde Ligue", "équipe pro féminine de Thonon Évian"), ("20 min", "bilan découverte offert")],
    "trust": [
        ("Palente Besançon Handball", "Prépa physique et mentale · montée en N2 sans perdre un match"),
        ("Thonon Évian Grand Genève", "Prépa physique · équipe pro féminine, Seconde Ligue"),
        ("Corona Boxe", "Prépa physique · boxeurs jusqu’au niveau pro"),
    ],
    "qual_h2": "Les qualités physiques qui comptent dans votre sport.",
    "qual_p": "On part des exigences de votre discipline et de votre poste, puis on travaille vos priorités. Pas de programme de salle générique.",
    "qualities": [
        ("shield", "Force", "La base pour être plus solide, plus puissant et moins exposé aux blessures."),
        ("bolt", "Explosivité et vitesse", "Détente, premiers appuis, accélérations et changements de direction."),
        ("pulse", "Endurance spécifique", "Répéter les efforts intenses aussi longtemps que votre sport l’exige."),
        ("target", "Prévention des blessures", "Renforcement ciblé des zones les plus sollicitées par votre pratique."),
        ("loop", "Gestion de la charge", "Doser l’entraînement entre club, compétitions et prépa pour rester frais."),
        ("timer", "Tests et retests", "Des mesures adaptées à votre matériel pour objectiver vos progrès."),
    ],
    "week_h2": "Votre prépa s’organise autour de votre sport, pas l’inverse.",
    "week_p": "Les séances AK PRIME se placent entre vos entraînements et vos compétitions, pour vous faire progresser sans vous fatiguer au mauvais moment.",
    "week_key": "Compétition",
    "week": [
        ("Lun", "Récup", "rest", "Mobilité, récupération active"),
        ("Mar", "Club", "club", "Entraînement de votre sport"),
        ("Mer", "Force", "prep", "Force et puissance, 45 min"),
        ("Jeu", "Club", "club", "Entraînement de votre sport"),
        ("Ven", "Activation", "prep", "Vitesse et activation, 20 min"),
        ("Sam", "Compét.", "key", "Le jour J"),
        ("Dim", "Repos", "rest", "Repos complet"),
    ],
    "legend": [("club", "Entraînement de votre sport"), ("prep", "Prépa AK PRIME"), ("key", "Compétition"), ("rest", "Récupération")],
    "gallery": """<section class="section section-dark sp-gallery-section" id="terrain">
  <div class="shell">
    <div class="section-heading"><span class="kicker">SUR LE TERRAIN</span><h2>Du handball au ring.</h2><p>Des athlètes accompagnés en préparation physique, en salle comme en compétition.</p></div>
    <div class="sp-gallery">
      <figure><img src="../assets/media/palente-victoire-salle.webp" alt="Les joueuses et le staff de Palente Besançon Handball célèbrent une victoire" width="1180" height="1000" loading="lazy" decoding="async"><figcaption>Handball : Palente, montée en N2</figcaption></figure>
      <figure><video src="../assets/media/boxe-medecine-ball-genoux.mp4" poster="../assets/media/boxe-medecine-ball-genoux.webp" autoplay muted loop playsinline preload="none" aria-label="Lancer de médecine-ball à genoux"></video><figcaption>Boxe : puissance au médecine-ball</figcaption></figure>
      <figure><video src="../assets/media/boxe-medecine-ball.mp4" poster="../assets/media/boxe-medecine-ball.webp" autoplay muted loop playsinline preload="none" aria-label="Lancer de médecine-ball contre le mur"></video><figcaption>Explosivité : lancers contre le mur</figcaption></figure>
    </div>
    <div class="sp-sport-links"><a href="../handball/">Préparation physique handball <span aria-hidden="true">↗</span></a><a href="../sports-de-combat/">Boxe et sports de combat <span aria-hidden="true">↗</span></a></div>
  </div>
</section>
""",
    "who_h2": "Vous pratiquez un sport et voulez passer un cap.",
    "who_p": "En club, en compétition ou en reprise : la préparation physique individualisée travaille vos besoins à vous, en complément de votre entraîneur.",
    "tiles": [
        ("OBJECTIF", "Sportifs en club", "Coordonner la préparation physique et les séances de votre discipline en tenant compte de la compétition."),
        ("OBJECTIF", "Objectifs de performance", "Développer vos qualités prioritaires avec des séances adaptées et des tests pertinents."),
        ("OBJECTIF", "Reprise progressive", "Reprendre l’entraînement et reconstruire des repères physiques, dans le respect des indications médicales lorsqu’elles existent."),
    ],
    "method_h2": "Une préparation pensée pour votre sport.<br>Pas un programme générique.",
    "method_p": "Chaque cycle tient compte de votre discipline, de votre calendrier et de vos séances de club. Les tests et le suivi de charge servent à décider, pas à remplir un tableau.",
    "process": [
        ("Comprendre", "Sport, poste, niveau, volume d’entraînement, historique de blessures et objectifs de la saison."),
        ("Évaluer", "Tests réalisables à distance selon votre matériel : force, saut, vitesse, lorsque c’est pertinent."),
        ("Planifier", "Séances placées autour des entraînements et des compétitions, avec des cycles adaptés à la saison."),
        ("Suivre", "Retours après chaque séance et suivi de la fatigue pour éviter la surcharge."),
        ("Adapter", "Ajustements selon vos retours et vos retests, avec analyse vidéo selon la formule."),
    ],
    "coach": "Diplômé d’un Master STAPS en entraînement et optimisation de la performance sportive, Alex Kieffer a assuré la préparation physique et mentale de Palente Besançon Handball (montée en N2 sans perdre un match), la préparation physique de l’équipe pro féminine de football de Thonon Évian Grand Genève (Seconde Ligue) et celle de boxeurs jusqu’au niveau pro au Corona Boxe. Les tests et le suivi de charge servent à prendre des décisions adaptées, sans promettre une progression identique pour tous.",
    "faq_h2": "Préparation physique à distance : vos questions.",
    "faq": [
        ("Comment fonctionne une préparation physique à distance ?", "Votre coach recueille vos objectifs, votre sport et vos contraintes, organise les séances et suit vos retours. Les outils et la fréquence des ajustements dépendent de la formule choisie."),
        ("La préparation physique à distance convient-elle aux sportifs amateurs ?", "Oui. Le suivi peut concerner des sportifs amateurs, des pratiquants réguliers et des athlètes en compétition. La difficulté, les objectifs et les tests sont adaptés au niveau de départ."),
        ("Quels tests peut-on réaliser sans être sur place ?", "Selon le matériel disponible, des tests de force, de saut ou de vitesse peuvent être retenus. Ils servent à suivre votre évolution et à guider les séances. Les offres Performance prévoient un retest à six semaines."),
        ("Comment prend-on en compte ma fatigue ?", "Les retours des séances et la perception de l’effort constituent une première base. Les formules Avancé et Premium proposent des indicateurs supplémentaires, selon les prestations détaillées sur le site."),
        ("Puis-je pratiquer un sport collectif avec ce programme ?", "Oui. Les séances peuvent être organisées autour des entraînements et matchs, en tenant compte de votre calendrier et de vos exigences physiques."),
        ("AK PRIME peut-il remplacer une rééducation après blessure ?", "Non. Le coaching ne remplace pas les soins, le diagnostic ni la rééducation assurés par un professionnel de santé. Les limitations et prescriptions éventuelles doivent être prises en compte."),
    ],
    "final_h2": "Parlons de votre saison.",
    "final_p": "20 minutes en visio pour faire le point sur votre sport, vos objectifs et la formule la plus adaptée. Gratuit et sans engagement.",
    "other_links": '<a href="../handball/">Handball <span aria-hidden="true">↗</span></a><a href="../sports-de-combat/">Sports de combat <span aria-hidden="true">↗</span></a><a href="../coaching-sportif/">Forme &amp; Santé <span aria-hidden="true">↗</span></a><a href="../preparation-mentale/">Préparation mentale <span aria-hidden="true">↗</span></a>',
}

FORME = {
    "slug": "coaching-sportif",
    "template": "coaching-sportif",
    "parent": None,
    "crumb": "Forme &amp; Santé",
    "title": "Coach sportif à distance | Programme personnalisé – AK PRIME",
    "description": "Coach sportif à distance diplômé STAPS : remise en forme, musculation, reprise du sport. Programme personnalisé selon votre niveau, votre emploi du temps et votre matériel, suivi sur Optitrainer.",
    "service_name": "Coaching sportif à distance",
    "service_type": "Coaching sportif individualisé : remise en forme, musculation, reprise",
    "eyebrow": "FORME &amp; SANTÉ · COACHING À DISTANCE",
    "h1": "Coach sportif à distance.",
    "h1_span": "Un programme qui s’adapte à votre vie.",
    "lede": "Remise en forme, musculation ou reprise du sport : progressez avec un programme construit pour votre niveau, votre emploi du temps et votre matériel, à la maison ou en salle, suivi par un préparateur physique diplômé.",
    "hero_note": "Master STAPS · Préparateur physique diplômé · 100 % à distance",
    "hero_media": ('<div class="sp-plan" role="img" aria-label="Exemple de séance de renforcement de 45 minutes : squat goblet, pompes inclinées, rowing haltère, fentes arrière et gainage">'
                   '<div class="sp-plan-head"><span>EXEMPLE DE SÉANCE</span><small>Semaine 3 · séance 1 sur 3</small></div>'
                   '<h3>Renforcement<span>45 min · à la maison</span></h3><ul>'
                   + "".join(f'<li><i>{n}</i><b>{e}</b><em>{r}</em></li>' for n, e, r in [
                       ("01", "Squat goblet", "3 × 10"), ("02", "Pompes inclinées", "3 × 8"),
                       ("03", "Rowing haltère", "3 × 10"), ("04", "Fentes arrière", "2 × 8 / jambe"),
                       ("05", "Gainage", "3 × 30 s")])
                   + '</ul><div class="sp-plan-foot"><span>Progression du cycle</span><div class="sp-plan-bar"><i style="width:62%"></i></div>'
                   '<small>Votre ressenti après la séance ajuste la suivante</small></div></div>'),
    "frame_class": "plan",
    "art_tag": "VOTRE PROGRAMME",
    "art_text": "Des séances claires, adaptées à votre niveau et à votre matériel.",
    "stats": [("Master 2", "STAPS · entraînement et performance"), ("100 %", "à distance, à la maison ou en salle"), ("Sur mesure", "selon votre niveau et votre matériel"), ("20 min", "bilan découverte offert")],
    "trust": [
        ("Master STAPS", "Entraînement et optimisation de la performance"),
        ("Préparateur physique", "Palente Besançon Handball, Thonon Évian, Corona Boxe"),
        ("Programme sur Optitrainer", "Vos séances, vos retours et votre suivi sur une appli"),
    ],
    "qual_h2": "Ce que vous allez travailler.",
    "qual_p": "Les mêmes principes que pour les sportifs que j’accompagne, adaptés à votre niveau et à votre quotidien.",
    "qualities": [
        ("shield", "Force et renforcement", "Muscler le corps de façon progressive, en salle ou à la maison."),
        ("pulse", "Condition physique", "Retrouver du souffle et de l’énergie au quotidien."),
        ("loop", "Mobilité et posture", "Bouger mieux, avec moins de raideurs et de gênes."),
        ("calendar", "Régularité", "Des séances réalistes que vous pouvez tenir dans votre emploi du temps."),
        ("home", "Votre matériel", "Salle, haltères, élastiques ou poids du corps : le programme s’adapte."),
        ("target", "Progression suivie", "Vos retours servent à ajuster les charges et la difficulté."),
    ],
    "week_h2": "Des séances qui rentrent dans votre semaine.",
    "week_p": "Le nombre et la durée des séances sont choisis selon vos disponibilités et votre récupération, pas imposés d’emblée.",
    "week_key": "Activité libre",
    "week": [
        ("Lun", "Séance 1", "prep", "Renforcement, 45 min"),
        ("Mar", "Repos", "rest", "Récupération"),
        ("Mer", "Séance 2", "prep", "Condition physique, 30 min"),
        ("Jeu", "Repos", "rest", "Récupération"),
        ("Ven", "Séance 3", "prep", "Renforcement, 45 min"),
        ("Sam", "Libre", "key", "Marche, vélo, sport plaisir"),
        ("Dim", "Repos", "rest", "Repos complet"),
    ],
    "legend": [("prep", "Séance AK PRIME"), ("key", "Activité libre"), ("rest", "Récupération")],
    "week_note": "Exemple indicatif avec 3 séances : votre semaine est construite selon vos disponibilités, votre niveau et votre formule.",
    "who_kicker": "VOTRE OBJECTIF, VOTRE RYTHME",
    "who_h2": "Un accompagnement pour avancer durablement.",
    "who_p": "Votre quotidien est pris en compte : emploi du temps, niveau de départ, matériel à domicile ou en salle et capacité à maintenir des séances régulières.",
    "tiles": [
        ("OBJECTIF", "Commencer ou reprendre", "Construire des habitudes d’entraînement progressives et adaptées à votre condition physique."),
        ("OBJECTIF", "Musculation et renforcement", "Développer force, condition physique générale et régularité avec une programmation individualisée."),
        ("OBJECTIF", "S’entraîner avec un emploi du temps chargé", "Organiser des séances réalisables en tenant compte des contraintes professionnelles et personnelles."),
    ],
    "method_h2": "Un cadre rigoureux.<br>Une progression qui vous ressemble.",
    "method_p": "Le programme se construit à partir de votre questionnaire initial. Vos retours d’entraînement et nos échanges permettent de le faire évoluer selon vos difficultés et votre niveau de suivi.",
    "process": [
        ("Faire le point", "Objectifs, expérience, disponibilités, matériel et contraintes déclarées."),
        ("Construire", "Séances de musculation ou de condition physique adaptées à votre situation."),
        ("S’entraîner", "Consignes de séance accessibles via Optitrainer pour garder un cadre régulier."),
        ("Suivre", "Ressenti, charge et bilans ; analyse technique vidéo selon les prestations."),
        ("Ajuster", "Corrections selon vos retours ou adaptation hebdomadaire renforcée selon l’offre."),
    ],
    "coach": "AK PRIME est fondé par Alex Kieffer, diplômé d’un Master STAPS en entraînement et optimisation de la performance sportive. Préparateur physique en handball, en football et en boxe, il applique la même rigueur à la remise en forme et à la musculation, sans imposer le même programme à tout le monde.",
    "faq_h2": "Coaching sportif à distance : vos questions.",
    "faq_p": "Les informations pratiques pour choisir un accompagnement adapté à votre situation.",
    "faq": [
        ("Le coaching sportif à distance convient-il aux débutants ?", "Oui. Le questionnaire initial permet de tenir compte de votre niveau de départ, puis de construire des séances adaptées et progressives."),
        ("Faut-il absolument s’inscrire dans une salle de sport ?", "Non. Votre équipement réel est pris en compte lors du bilan : salle, haltères, élastiques ou matériel à domicile selon les objectifs définis."),
        ("Comment le coach suit-il mon entraînement ?", "Vous renseignez vos séances et vos retours. Optitrainer, les bilans et les échanges servent à suivre la charge et à ajuster la programmation selon votre formule."),
        ("Quelles différences entre Standard et Renforcé ?", "Les deux offrent un programme individualisé. Renforcé prévoit un suivi de l’état de forme et des adaptations hebdomadaires plus fréquentes, ainsi que davantage de visios et d’analyses vidéo."),
        ("Peut-on travailler un objectif de composition corporelle ?", "La programmation peut contribuer à améliorer la condition physique et la composition corporelle, sans résultat garanti. La formule Renforcé peut inclure un budget calorique et de macronutriments, sans prise en charge diététique médicale."),
        ("Combien de séances dois-je faire chaque semaine ?", "Le nombre de séances est fixé en fonction de vos disponibilités, de vos objectifs et de votre récupération plutôt qu’imposé d’emblée."),
    ],
    "final_h2": "Parlons de votre objectif.",
    "final_p": "20 minutes en visio pour faire le point sur votre niveau, vos disponibilités et la formule la plus adaptée. Gratuit et sans engagement.",
    "other_links": '<a href="../preparation-physique/">Préparation physique <span aria-hidden="true">↗</span></a><a href="../preparation-mentale/">Préparation mentale <span aria-hidden="true">↗</span></a>',
}

MENTAL = {
    "slug": "preparation-mentale",
    "template": "preparation-mentale",
    "parent": None,
    "crumb": "Préparation mentale",
    "title": "Préparateur mental sportif à distance | AK PRIME",
    "description": "Préparation mentale sportive à distance : confiance, concentration, gestion de la pression et routines de match. Accompagnement non clinique pour sportifs et particuliers, en visio.",
    "service_name": "Préparation mentale à distance",
    "service_type": "Préparation mentale sportive non clinique",
    "eyebrow": "PRÉPARATION MENTALE · À DISTANCE",
    "h1": "Préparation mentale à distance.",
    "h1_span": "Être prêt quand ça compte.",
    "lede": "Confiance, concentration, gestion de la pression, recentrage après une erreur : développez des routines concrètes, entraînées et adaptées à vos compétitions ou à vos situations du quotidien.",
    "hero_note": "Prépa physique et mentale à Palente Besançon Handball · Master STAPS · Approche non clinique",
    "hero_media": '<img src="../assets/media/palente-victoire.webp" alt="Les joueuses et le staff de Palente Besançon Handball réunis en cercle pendant un match" width="840" height="660" fetchpriority="high" decoding="async">',
    "frame_class": "wide",
    "art_tag": "PRÉPA MENTALE · PALENTE",
    "art_text": "Palente Besançon Handball : montée en N2 sans perdre un match.",
    "stats": [("N2", "montée invaincue avec Palente, en prépa physique et mentale"), ("Non clinique", "ni diagnostic ni psychothérapie"), ("100 %", "à distance, en visio"), ("20 min", "bilan découverte offert")],
    "trust": [
        ("Palente Besançon Handball", "Prépa physique et mentale · montée en N2 sans perdre un match"),
        ("Master STAPS", "Entraînement et optimisation de la performance"),
        ("Approche non clinique", "Des outils concrets, sans diagnostic ni psychothérapie"),
    ],
    "qual_h2": "Les ressources mentales qu’on entraîne.",
    "qual_p": "Le mental se travaille comme le physique : avec des outils précis, répétés à l’entraînement avant d’être utilisés le jour J.",
    "qualities": [
        ("mountain", "Confiance", "Construire des repères solides sur ce que vous savez faire."),
        ("eye", "Concentration", "Savoir où porter son attention, et la ramener quand elle s’échappe."),
        ("wind", "Gestion de la pression", "Respiration et routines pour aborder les moments importants."),
        ("calendar", "Routines de compétition", "Avant, pendant et après le match : un fil conducteur répété."),
        ("loop", "Rebondir après une erreur", "Se recentrer vite pour jouer l’action suivante."),
        ("spark", "Imagerie mentale", "Se projeter dans les situations clés pour mieux les aborder."),
    ],
    "week_kicker": "EXEMPLE DE ROUTINE",
    "week_h2": "Une préparation qui se construit avant le jour J.",
    "week_p": "Les outils sont entraînés en amont puis utilisés en compétition, avec un débriefing pour les ajuster.",
    "week_key": "Compétition",
    "week": [
        ("J-3", "Imagerie", "prep", "Visualiser les situations clés"),
        ("J-1", "Routine", "prep", "Repères et mots-clés"),
        ("Avant", "Activation", "prep", "Respiration et recentrage"),
        ("Jour J", "Match", "key", "Les outils en situation"),
        ("Après", "Débrief", "rest", "Ce qui a marché, ce qu’on ajuste"),
    ],
    "legend": [("prep", "Outil entraîné"), ("key", "Compétition"), ("rest", "Débriefing")],
    "week_note": "Exemple indicatif pour un sportif : les outils et le rythme sont choisis selon vos besoins, vos échéances et votre formule.",
    "gallery": """<section class="section section-dark sp-gallery-section" id="victoires">
  <div class="shell">
    <div class="section-heading"><span class="kicker">SUR LE TERRAIN</span><h2>Le mental au service du collectif.</h2><p>Avec Palente Besançon Handball, en préparation physique et mentale : une saison invaincue et la montée en N2.</p></div>
    <div class="sp-gallery one">
      <figure><img src="../assets/media/palente-victoire-salle.webp" alt="Les joueuses et le staff de Palente Besançon Handball célèbrent une victoire" width="1180" height="1000" loading="lazy" decoding="async"><figcaption>La victoire, ensemble</figcaption></figure>
    </div>
  </div>
</section>
""",
    "who_kicker": "MENTAL SPORTIF &amp; QUOTIDIEN",
    "who_h2": "Une méthode adaptée aux situations qui comptent.",
    "who_p": "Les besoins ne sont pas identiques avant une compétition, après une erreur ou dans une situation exigeante du quotidien. L’accompagnement part de votre contexte réel, sans routine universelle.",
    "tiles": [
        ("OBJECTIF", "Avant une compétition", "Préparer des routines et des repères d’attention pour aborder une échéance sportive."),
        ("OBJECTIF", "Pendant et après l’effort", "Travailler le recentrage, le débriefing et les stratégies utilisables après une erreur."),
        ("OBJECTIF", "Dans le quotidien", "Développer des routines de confiance et de concentration face à des objectifs non sportifs, dans un cadre non clinique."),
    ],
    "method_h2": "Un cadre rigoureux.<br>Une progression qui vous ressemble.",
    "method_p": "L’accompagnement combine échanges, exercices et retours d’expérience. Les outils choisis sont mis en pratique, puis adaptés selon les situations vécues, sans promettre de transformation immédiate.",
    "process": [
        ("Comprendre", "Échanger sur les objectifs, les situations difficiles et le contexte."),
        ("Prioriser", "Identifier ce qui mérite d’être travaillé : confiance, attention ou pression."),
        ("Construire", "Respiration, imagerie, mots-clés ou routines selon le besoin."),
        ("Pratiquer", "Mettre les outils à l’essai à l’entraînement, en match ou au quotidien."),
        ("Ajuster", "Débriefer, observer leur pertinence et les faire évoluer."),
    ],
    "coach": "Diplômé d’un Master STAPS en entraînement et optimisation de la performance sportive, Alex Kieffer a assuré la préparation physique et mentale de Palente Besançon Handball, montée en N2 sans perdre un match, avec des exercices d’attention et des routines autour de la compétition. L’accompagnement proposé ici reste non clinique : il ne constitue ni un diagnostic psychologique ni une psychothérapie.",
    "faq_h2": "Préparation mentale : vos questions.",
    "faq_p": "Les informations pratiques pour choisir un accompagnement adapté à votre situation.",
    "faq": [
        ("Quel est l’intérêt de la préparation mentale sportive ?", "Elle permet d’explorer des stratégies de concentration, de préparation de compétition, de recentrage après une erreur et de gestion de la pression. Aucun résultat n’est garanti."),
        ("Peut-on faire de la préparation mentale entièrement à distance ?", "Oui. Les échanges en visioconférence et les exercices à utiliser dans votre environnement peuvent être proposés à distance, selon la formule."),
        ("Faut-il être sportif de haut niveau pour commencer ?", "Non. Le travail peut concerner des pratiquants amateurs ou confirmés. Les outils et les objectifs sont adaptés à la situation de chacun."),
        ("Quelles routines travailler avant un match important ?", "Selon les besoins, respiration, imagerie, mots-clés, préparation attentionnelle et débriefing peuvent être explorés. Ces routines doivent être entraînées et adaptées, pas imposées le jour du match."),
        ("La formule Particulier est-elle différente de la formule Sportif ?", "Oui. Particulier concerne les ressources mentales du quotidien ; Sportif articule le travail autour de l’entraînement, de la compétition et du calendrier sportif."),
        ("Est-ce la même chose qu’un suivi psychologique ?", "Non. AK PRIME propose un accompagnement mental non clinique, sans diagnostic ni psychothérapie. En cas de souffrance psychique ou de symptômes persistants, contactez un professionnel de santé qualifié."),
    ],
    "final_h2": "Parlons de vos prochaines échéances.",
    "final_p": "20 minutes en visio pour faire le point sur vos besoins et la formule la plus adaptée. Gratuit et sans engagement.",
    "other_links": '<a href="../preparation-physique/">Préparation physique <span aria-hidden="true">↗</span></a><a href="../handball/">Handball <span aria-hidden="true">↗</span></a><a href="../coaching-sportif/">Forme &amp; Santé <span aria-hidden="true">↗</span></a>',
}

if __name__ == "__main__":
    for page in (HANDBALL, COMBAT, PHYSIQUE, FORME, MENTAL):
        build(page)

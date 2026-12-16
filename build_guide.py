#!/usr/bin/env python3
"""Generate MTG Commander KB User Guide PDF"""

from reportlab.lib.pagesizes import letter
from reportlab.lib.units import inch
from reportlab.lib.colors import HexColor
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.enums import TA_LEFT, TA_CENTER
from reportlab.platypus import (
    SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle,
    PageBreak, KeepTogether, HRFlowable
)
from reportlab.pdfgen import canvas as pdfcanvas

# ── Colors ──
PURPLE = HexColor('#7c3aed')
PURPLE_DARK = HexColor('#4c1d95')
PURPLE_LIGHT = HexColor('#a78bfa')
GOLD = HexColor('#f59e0b')
DARK_BG = HexColor('#1a1a2e')
SURFACE = HexColor('#252540')
TEXT_WHITE = HexColor('#f0f0f5')
TEXT_MUTED = HexColor('#9ca3af')
ACCENT_GREEN = HexColor('#10b981')
ACCENT_BLUE = HexColor('#3b82f6')
ACCENT_RED = HexColor('#ef4444')
WHITE = HexColor('#ffffff')
BLACK = HexColor('#000000')
LIGHT_BG = HexColor('#f8f9fa')
BORDER = HexColor('#e5e7eb')

# ── Styles ──
sTitle = ParagraphStyle('sTitle', fontName='Helvetica-Bold', fontSize=28,
    textColor=PURPLE_DARK, alignment=TA_CENTER, spaceAfter=6)
sSubtitle = ParagraphStyle('sSubtitle', fontName='Helvetica', fontSize=12,
    textColor=TEXT_MUTED, alignment=TA_CENTER, spaceAfter=24)
sH1 = ParagraphStyle('sH1', fontName='Helvetica-Bold', fontSize=20,
    textColor=PURPLE_DARK, spaceBefore=18, spaceAfter=10,
    borderWidth=0, borderPadding=0)
sH2 = ParagraphStyle('sH2', fontName='Helvetica-Bold', fontSize=14,
    textColor=PURPLE, spaceBefore=14, spaceAfter=6)
sH3 = ParagraphStyle('sH3', fontName='Helvetica-Bold', fontSize=11,
    textColor=ACCENT_BLUE, spaceBefore=10, spaceAfter=4)
sBody = ParagraphStyle('sBody', fontName='Helvetica', fontSize=9.5,
    textColor=BLACK, leading=14, spaceAfter=6)
sBullet = ParagraphStyle('sBullet', fontName='Helvetica', fontSize=9.5,
    textColor=BLACK, leading=14, spaceAfter=3,
    leftIndent=18, bulletIndent=6, bulletFontSize=9)
sTip = ParagraphStyle('sTip', fontName='Helvetica-Oblique', fontSize=9,
    textColor=PURPLE, leading=13, spaceAfter=6,
    leftIndent=12, borderWidth=1, borderColor=PURPLE_LIGHT,
    borderPadding=8, backColor=HexColor('#f5f3ff'))
sNav = ParagraphStyle('sNav', fontName='Helvetica-Bold', fontSize=10,
    textColor=WHITE, leading=14, spaceAfter=2, alignment=TA_CENTER)
sNavDesc = ParagraphStyle('sNavDesc', fontName='Helvetica', fontSize=8.5,
    textColor=TEXT_WHITE, leading=12, alignment=TA_CENTER, spaceAfter=2)
sFooter = ParagraphStyle('sFooter', fontName='Helvetica', fontSize=7.5,
    textColor=TEXT_MUTED, alignment=TA_CENTER)
sTOC = ParagraphStyle('sTOC', fontName='Helvetica', fontSize=10,
    textColor=PURPLE_DARK, leading=18, leftIndent=12)

def hr():
    return HRFlowable(width="100%", thickness=1, color=BORDER, spaceAfter=10, spaceBefore=6)

def tip(text):
    return Paragraph(f"<b>Tip:</b> {text}", sTip)

def bullet(text):
    return Paragraph(f"<bullet>&bull;</bullet>{text}", sBullet)

def nav_cell(icon, label, desc):
    return [
        Paragraph(f"<font size='16'>{icon}</font>", sNav),
        Paragraph(f"<b>{label}</b>", sNav),
        Paragraph(desc, sNavDesc),
    ]

def section_box(title, items):
    """Create a feature box with title and bullet items"""
    rows = [[Paragraph(f"<b>{title}</b>", ParagraphStyle('boxHead',
        fontName='Helvetica-Bold', fontSize=10, textColor=PURPLE_DARK))]]
    for item in items:
        rows.append([Paragraph(f"&bull; {item}", ParagraphStyle('boxItem',
            fontName='Helvetica', fontSize=9, textColor=BLACK, leading=13,
            leftIndent=10))])
    t = Table(rows, colWidths=[5.5*inch])
    t.setStyle(TableStyle([
        ('BACKGROUND', (0,0), (-1,0), HexColor('#ede9fe')),
        ('BACKGROUND', (0,1), (-1,-1), WHITE),
        ('BOX', (0,0), (-1,-1), 0.5, PURPLE_LIGHT),
        ('TOPPADDING', (0,0), (-1,-1), 4),
        ('BOTTOMPADDING', (0,0), (-1,-1), 4),
        ('LEFTPADDING', (0,0), (-1,-1), 10),
        ('RIGHTPADDING', (0,0), (-1,-1), 10),
    ]))
    return t

class FooterCanvas(pdfcanvas.Canvas):
    def __init__(self, *args, **kwargs):
        pdfcanvas.Canvas.__init__(self, *args, **kwargs)
        self.pages = []
    def showPage(self):
        self.pages.append(dict(self.__dict__))
        self._startPage()
    def save(self):
        num_pages = len(self.pages)
        for i, page in enumerate(self.pages):
            self.__dict__.update(page)
            self.setFont('Helvetica', 7.5)
            self.setFillColor(TEXT_MUTED)
            self.drawCentredString(letter[0]/2, 30,
                f"MTG Commander KB User Guide  |  Page {i+1} of {num_pages}  |  mtg.davidsaga.com")
            pdfcanvas.Canvas.showPage(self)
        pdfcanvas.Canvas.save(self)

def build():
    doc = SimpleDocTemplate("MTG_Commander_KB_Guide.pdf", pagesize=letter,
        topMargin=0.6*inch, bottomMargin=0.7*inch,
        leftMargin=0.75*inch, rightMargin=0.75*inch)

    story = []
    W = doc.width

    # ════════════════════════════════════════════
    # COVER PAGE
    # ════════════════════════════════════════════
    story.append(Spacer(1, 1.5*inch))
    story.append(Paragraph("MTG Commander KB", sTitle))
    story.append(Paragraph("User Guide", ParagraphStyle('sub2',
        fontName='Helvetica', fontSize=18, textColor=GOLD, alignment=TA_CENTER, spaceAfter=8)))
    story.append(Paragraph("Your personal Commander deck companion", sSubtitle))
    story.append(hr())
    story.append(Spacer(1, 0.3*inch))

    # Nav overview table
    nav_data = [
        [Paragraph("<font size='14'>&#x1F0CF;</font><br/><b>My Deck</b><br/><font size='8' color='#6b7280'>Build, analyze, optimize</font>", sNav),
         Paragraph("<font size='14'>&#x1F4E6;</font><br/><b>Inventory</b><br/><font size='8' color='#6b7280'>Cards you own</font>", sNav),
         Paragraph("<font size='14'>&#x1F4F7;</font><br/><b>Scan</b><br/><font size='8' color='#6b7280'>Photo card lookup</font>", sNav)],
        [Paragraph("<font size='14'>&#x2696;</font><br/><b>Compare</b><br/><font size='8' color='#6b7280'>Side-by-side cards</font>", sNav),
         Paragraph("<font size='14'>&#x1F50D;</font><br/><b>Search</b><br/><font size='8' color='#6b7280'>Find any card</font>", sNav),
         Paragraph("<font size='14'>&#x22EF;</font><br/><b>More</b><br/><font size='8' color='#6b7280'>Playtest, Pods, Rules</font>", sNav)],
    ]
    nav_table = Table(nav_data, colWidths=[W/3]*3, rowHeights=[0.9*inch]*2)
    nav_table.setStyle(TableStyle([
        ('BACKGROUND', (0,0), (-1,-1), SURFACE),
        ('BOX', (0,0), (-1,-1), 1, PURPLE),
        ('INNERGRID', (0,0), (-1,-1), 0.5, PURPLE_LIGHT),
        ('VALIGN', (0,0), (-1,-1), 'MIDDLE'),
        ('TOPPADDING', (0,0), (-1,-1), 8),
        ('BOTTOMPADDING', (0,0), (-1,-1), 8),
        ('ROUNDEDCORNERS', [8,8,8,8]),
    ]))
    story.append(nav_table)
    story.append(Spacer(1, 0.4*inch))

    story.append(Paragraph("All features available at <b>mtg.davidsaga.com</b>",
        ParagraphStyle('url', fontName='Helvetica', fontSize=11,
            textColor=PURPLE, alignment=TA_CENTER, spaceAfter=6)))
    story.append(Paragraph("Install as an app on your phone for the best experience",
        ParagraphStyle('install', fontName='Helvetica', fontSize=9,
            textColor=TEXT_MUTED, alignment=TA_CENTER)))

    story.append(PageBreak())

    # ════════════════════════════════════════════
    # TABLE OF CONTENTS
    # ════════════════════════════════════════════
    story.append(Paragraph("Table of Contents", sH1))
    story.append(hr())
    toc_items = [
        "1. Getting Started",
        "2. Navigation Overview",
        "3. My Deck Tab",
        "4. Deck Toolbar Features",
        "5. Card Detail Modal",
        "6. Inventory Tab",
        "7. Scan Tab & Live Camera",
        "8. Compare Tab",
        "9. Search Tab",
        "10. Playtest: Goldfish & AI Opponent",
        "11. Keywords, Rules & Strategy",
        "12. Wishlist",
        "13. Pods & Playgroups",
        "14. Trade Matching",
        "15. Profile & Cloud Sync",
        "16. Install as App (PWA)",
    ]
    for item in toc_items:
        story.append(Paragraph(item, sTOC))
    story.append(PageBreak())

    # ════════════════════════════════════════════
    # 1. GETTING STARTED
    # ════════════════════════════════════════════
    story.append(Paragraph("1. Getting Started", sH1))
    story.append(hr())
    story.append(Paragraph(
        "MTG Commander KB is a Progressive Web App (PWA) that runs in your browser "
        "and can be installed on your phone or desktop for offline access. "
        "No app store download needed.", sBody))
    story.append(Spacer(1, 6))
    story.append(Paragraph("Quick Start Steps", sH2))
    story.append(bullet("<b>Open</b> mtg.davidsaga.com on your phone or computer"))
    story.append(bullet("<b>Create an account</b> by tapping <b>Sign in</b> (top right corner)"))
    story.append(bullet("<b>Create your first deck</b> using the <b>+ New</b> button"))
    story.append(bullet("<b>Add cards</b> by searching, scanning with your camera, or importing a deck list"))
    story.append(bullet("<b>Install as app</b> when prompted for the best mobile experience"))
    story.append(Spacer(1, 6))
    story.append(tip("Sign in to sync your decks across devices. Without an account, data is stored locally on your device only."))

    # ════════════════════════════════════════════
    # 2. NAVIGATION
    # ════════════════════════════════════════════
    story.append(Spacer(1, 10))
    story.append(Paragraph("2. Navigation Overview", sH1))
    story.append(hr())
    story.append(Paragraph(
        "The app has six main tabs at the top of the screen. "
        "The last tab (<b>More ...</b>) opens a dropdown with additional features.", sBody))
    story.append(Spacer(1, 6))

    tabs = [
        ["Tab", "Icon", "What It Does"],
        ["My Deck", "Cards", "View, build, and analyze your Commander deck"],
        ["Inventory", "Box", "Track all cards you physically own"],
        ["Scan", "Camera", "Take photos to identify cards instantly"],
        ["Compare", "Scale", "Compare two cards side by side"],
        ["Search", "Magnifier", "Search Scryfall's entire card database"],
        ["More ...", "Dots", "Playtest, Keywords, Rules, Wishlist, Pods"],
    ]
    tab_table = Table(tabs, colWidths=[1.1*inch, 0.8*inch, 4*inch])
    tab_table.setStyle(TableStyle([
        ('BACKGROUND', (0,0), (-1,0), PURPLE_DARK),
        ('TEXTCOLOR', (0,0), (-1,0), WHITE),
        ('FONTNAME', (0,0), (-1,0), 'Helvetica-Bold'),
        ('FONTSIZE', (0,0), (-1,-1), 9),
        ('BACKGROUND', (0,1), (-1,-1), LIGHT_BG),
        ('BOX', (0,0), (-1,-1), 0.5, BORDER),
        ('INNERGRID', (0,0), (-1,-1), 0.5, BORDER),
        ('TOPPADDING', (0,0), (-1,-1), 5),
        ('BOTTOMPADDING', (0,0), (-1,-1), 5),
        ('LEFTPADDING', (0,0), (-1,-1), 8),
        ('VALIGN', (0,0), (-1,-1), 'MIDDLE'),
    ]))
    story.append(tab_table)
    story.append(Spacer(1, 6))

    more_items = [
        ["Sub-tab", "Icon", "What It Does"],
        ["Playtest", "Gamepad", "Goldfish solo or play against an AI opponent"],
        ["Keywords", "Book", "MTG keyword glossary with explanations"],
        ["Rules", "Scroll", "Commander format rules quick reference"],
        ["Wishlist", "Star", "Cards you want to buy, with price tracking"],
        ["Pods", "People", "Manage playgroups, track games, find trades"],
    ]
    more_table = Table(more_items, colWidths=[1.1*inch, 0.8*inch, 4*inch])
    more_table.setStyle(TableStyle([
        ('BACKGROUND', (0,0), (-1,0), PURPLE),
        ('TEXTCOLOR', (0,0), (-1,0), WHITE),
        ('FONTNAME', (0,0), (-1,0), 'Helvetica-Bold'),
        ('FONTSIZE', (0,0), (-1,-1), 9),
        ('BACKGROUND', (0,1), (-1,-1), LIGHT_BG),
        ('BOX', (0,0), (-1,-1), 0.5, BORDER),
        ('INNERGRID', (0,0), (-1,-1), 0.5, BORDER),
        ('TOPPADDING', (0,0), (-1,-1), 5),
        ('BOTTOMPADDING', (0,0), (-1,-1), 5),
        ('LEFTPADDING', (0,0), (-1,-1), 8),
        ('VALIGN', (0,0), (-1,-1), 'MIDDLE'),
    ]))
    story.append(Paragraph("<b>Inside the More menu:</b>", sBody))
    story.append(more_table)

    story.append(PageBreak())

    # ════════════════════════════════════════════
    # 3. MY DECK TAB
    # ════════════════════════════════════════════
    story.append(Paragraph("3. My Deck Tab", sH1))
    story.append(hr())
    story.append(Paragraph(
        "This is your home base. It shows all cards in your active deck organized by "
        "category (creatures, lands, artifacts, etc.) or by custom tags you assign.", sBody))

    story.append(Paragraph("Deck Management", sH2))
    story.append(bullet("<b>Deck Selector</b> (dropdown at top): Switch between your saved decks"))
    story.append(bullet("<b>+ New</b>: Create a new deck from scratch"))
    story.append(bullet("<b>Rename</b>: Change the active deck's name"))
    story.append(bullet("<b>Duplicate</b>: Clone the current deck to try variations"))
    story.append(bullet("<b>Cost</b>: Set a budget target for the deck"))
    story.append(bullet("<b>Delete</b>: Remove the active deck permanently"))
    story.append(bullet("<b>Description box</b>: Write notes about your deck's strategy, win conditions, mulligan priorities"))

    story.append(Paragraph("Import & Export", sH2))
    story.append(Paragraph(
        "Bring decks from other platforms or share yours. Tap <b>Import</b> to open the import panel.", sBody))
    story.append(bullet("<b>Paste List</b>: Paste a deck list from Moxfield, Archidekt, Arena, or MTGO. Format is auto-detected"))
    story.append(bullet("<b>File</b>: Upload .txt, .csv, .dek, or .json deck files"))
    story.append(bullet("<b>URL</b>: Paste a public Moxfield or Archidekt deck URL to import directly"))
    story.append(bullet("<b>Export</b>: Download your deck as a text file compatible with other platforms"))
    story.append(Spacer(1, 4))
    story.append(tip("You can also scan an entire physical deck using the \"Scan deck\" button, which opens batch photo mode."))

    story.append(Paragraph("Card Categories", sH2))
    story.append(Paragraph(
        "Each card in your deck is automatically categorized by type (Creature, Land, Instant, etc.). "
        "You can also assign custom categories like Ramp, Removal, Card Draw, Win Condition, etc. "
        "Tap any card to open its detail modal, where you can change its category.", sBody))

    story.append(PageBreak())

    # ════════════════════════════════════════════
    # 4. DECK TOOLBAR FEATURES
    # ════════════════════════════════════════════
    story.append(Paragraph("4. Deck Toolbar Features", sH1))
    story.append(hr())
    story.append(Paragraph(
        "The deck toolbar (below the deck selector) has powerful analysis and building tools. "
        "Each button opens a panel below the toolbar.", sBody))
    story.append(Spacer(1, 6))

    # Strategy
    story.append(Paragraph("Strategy Guide", sH2))
    story.append(Paragraph(
        "Button: <b>Strategy</b>. Generates an AI-powered strategy breakdown of your deck, "
        "including win conditions, key combos, mulligan advice, and gameplay tips based on "
        "your actual card list.", sBody))

    # History
    story.append(Paragraph("Deck Evolution Timeline (History)", sH2))
    story.append(Paragraph(
        "Button: <b>History</b>. Track every change to your deck over time. "
        "See which cards were added or removed, compare versions, and restore previous builds. "
        "Great for seeing how your deck evolved after playtesting.", sBody))

    # Power Level
    story.append(Paragraph("Power Level & Bracket Rating", sH2))
    story.append(Paragraph(
        "Button: <b>Power</b>. Automatically rates your deck on the official Commander bracket system. "
        "Analyzes fast mana, tutors, infinite combos, and stax pieces to give you a power level score "
        "you can share with your playgroup before a game.", sBody))
    story.append(tip("Use this before sitting down at a new table so everyone knows what power level to expect."))

    # Mana Base
    story.append(Paragraph("Mana Base Analysis", sH2))
    story.append(Paragraph(
        "Button: <b>Mana</b>. Deep analysis of your mana base: color distribution pie chart, "
        "mana curve bar chart, land count recommendations, color pip requirements vs. sources, "
        "and suggestions for mana base improvements.", sBody))

    # Combos
    story.append(Paragraph("Combo & Synergy Detection", sH2))
    story.append(Paragraph(
        "Button: <b>Combos</b>. Scans your deck for known infinite combos using the Commander Spellbook database. "
        "Also detects synergy clusters: groups of cards that work particularly well together even if they "
        "are not infinite combos. Helps you discover interactions you might have missed.", sBody))

    # AI Suggestions
    story.append(Paragraph("AI Deck Suggestions", sH2))
    story.append(Paragraph(
        "Button: <b>Suggest</b>. Recommends cards to add to your deck based on your commander, "
        "existing cards, and strategy. Shows popular cards from EDHREC data, budget alternatives, "
        "and cards that fill gaps in your deck (e.g., not enough removal, card draw, or ramp).", sBody))

    # Natural Language Card Finder
    story.append(Paragraph("Natural Language Card Finder", sH2))
    story.append(Paragraph(
        "Button: <b>Find Card</b>. Describe what you need in plain English: "
        "\"I need something that draws cards when creatures die\" or "
        "\"a cheap artifact that ramps and fixes colors.\" The app translates your description "
        "into a Scryfall query and shows matching cards with prices, buy links, and a proxy print option.", sBody))
    story.append(tip("This is your best tool when you know WHAT you need but not WHICH card does it."))

    # Share
    story.append(Paragraph("Share & Copy Link", sH2))
    story.append(Paragraph(
        "Buttons: <b>Share deck</b> / <b>Copy Deck URL</b>. Generate a shareable link to your deck "
        "that anyone can view (read-only). Great for sharing builds with your playgroup or online.", sBody))

    story.append(PageBreak())

    # ════════════════════════════════════════════
    # 5. CARD DETAIL MODAL
    # ════════════════════════════════════════════
    story.append(Paragraph("5. Card Detail Modal", sH1))
    story.append(hr())
    story.append(Paragraph(
        "Tap any card name anywhere in the app to open its detail modal. This is your "
        "one-stop shop for everything about a card.", sBody))
    story.append(Spacer(1, 6))
    story.append(bullet("<b>Card image</b>: Full art and oracle text"))
    story.append(bullet("<b>Rulings</b>: Official judge rulings from Scryfall"))
    story.append(bullet("<b>All printings</b>: Every set the card was printed in, with prices for each"))
    story.append(bullet("<b>Budget alternatives</b>: Cheaper cards that do something similar"))
    story.append(bullet("<b>Price info</b>: Current market prices from TCGPlayer/CardKingdom"))
    story.append(bullet("<b>Buy link</b>: Direct link to purchase the card"))
    story.append(bullet("<b>Proxy print</b>: Download a printable proxy image"))
    story.append(bullet("<b>Category assignment</b>: Change the card's role category in your deck"))
    story.append(bullet("<b>Swap picker</b>: Find replacement cards to swap in"))
    story.append(bullet("<b>Add to inventory/wishlist</b>: Track ownership or buying intent"))

    # ════════════════════════════════════════════
    # 6. INVENTORY TAB
    # ════════════════════════════════════════════
    story.append(Spacer(1, 10))
    story.append(Paragraph("6. Inventory Tab", sH1))
    story.append(hr())
    story.append(Paragraph(
        "Track every MTG card you physically own, not just what is in your decks. "
        "The inventory badge on the tab shows your total card count.", sBody))
    story.append(Spacer(1, 6))
    story.append(bullet("<b>Add cards</b>: Use the search bar at the top, or add from card detail modals"))
    story.append(bullet("<b>Quantity tracking</b>: Adjust how many copies you own"))
    story.append(bullet("<b>Total value</b>: See the estimated value of your entire collection"))
    story.append(bullet("<b>Trade matching</b>: Your inventory feeds the trade matching system in Pods"))
    story.append(Spacer(1, 4))
    story.append(tip("When building a deck, the app shows which cards you already own in your inventory so you know what to buy."))

    # ════════════════════════════════════════════
    # 7. SCAN TAB & LIVE CAMERA
    # ════════════════════════════════════════════
    story.append(Spacer(1, 10))
    story.append(Paragraph("7. Scan Tab & Live Camera Scanner", sH1))
    story.append(hr())
    story.append(Paragraph("Photo Scan (Batch Mode)", sH2))
    story.append(Paragraph(
        "The <b>Scan</b> tab lets you take photos of individual cards. "
        "Take a clear photo, and the server-side AI identifies the card, "
        "showing you matches with confidence scores. You can then add identified cards "
        "to your deck or inventory in bulk.", sBody))

    story.append(Paragraph("Live Camera Scanner", sH2))
    story.append(Paragraph(
        "Inside the Scan tab, tap the purple <b>Live Scan</b> button to open the real-time camera scanner. "
        "This opens a fullscreen camera overlay:", sBody))
    story.append(bullet("<b>Align your card</b> inside the guide frame on screen"))
    story.append(bullet("<b>Tap the capture button</b> to snap and identify"))
    story.append(bullet("<b>Auto-scan mode</b>: Toggle auto-capture to scan every 3 seconds automatically"))
    story.append(bullet("<b>Results panel</b>: Shows identified cards with thumbnails, type, and price"))
    story.append(bullet("<b>Add buttons</b>: Quickly add found cards to your active deck or inventory"))
    story.append(Spacer(1, 4))
    story.append(tip("Use Live Scan to quickly catalog a pile of cards. Turn on auto-scan, then slide cards under the camera one by one."))

    story.append(PageBreak())

    # ════════════════════════════════════════════
    # 8. COMPARE TAB
    # ════════════════════════════════════════════
    story.append(Paragraph("8. Compare Tab", sH1))
    story.append(hr())
    story.append(Paragraph(
        "Put two cards side by side to compare stats, abilities, mana cost, and price. "
        "Great for deciding between two similar cards for a deck slot. "
        "Search for each card using the search boxes, and the comparison view shows "
        "differences highlighted.", sBody))

    # ════════════════════════════════════════════
    # 9. SEARCH TAB
    # ════════════════════════════════════════════
    story.append(Spacer(1, 10))
    story.append(Paragraph("9. Search Tab", sH1))
    story.append(hr())
    story.append(Paragraph(
        "Full-text search powered by Scryfall's database of every MTG card ever printed. "
        "Type a card name, keyword, or type line and get instant results with card images, "
        "prices, and quick-add buttons.", sBody))
    story.append(Spacer(1, 4))
    story.append(bullet("<b>Name search</b>: Type any part of a card name"))
    story.append(bullet("<b>Results</b>: Shows card image, type, mana cost, and price"))
    story.append(bullet("<b>Tap a result</b>: Opens the full card detail modal"))
    story.append(bullet("<b>Quick actions</b>: Add to deck, inventory, or wishlist directly from results"))

    # ════════════════════════════════════════════
    # 10. PLAYTEST
    # ════════════════════════════════════════════
    story.append(Spacer(1, 10))
    story.append(Paragraph("10. Playtest: Goldfish & AI Opponent", sH1))
    story.append(hr())
    story.append(Paragraph(
        "Find it: <b>More ... > Playtest</b>. Two playtesting modes to practice your deck.", sBody))

    story.append(Paragraph("Goldfish Mode (Solo)", sH2))
    story.append(Paragraph(
        "Play your deck against no opponent (\"goldfishing\") to practice your opening hands, "
        "mana curves, and combos.", sBody))
    story.append(bullet("<b>London Mulligan</b>: Draw 7, choose to keep or mulligan (put cards on bottom)"))
    story.append(bullet("<b>Turn structure</b>: Untap, draw, play cards, advance turns"))
    story.append(bullet("<b>Board zones</b>: Hand, Battlefield, Graveyard, Exile, Command Zone"))
    story.append(bullet("<b>Tap/Untap</b>: Tap cards on the battlefield to track mana and attackers"))
    story.append(bullet("<b>Life counter</b>: Track your life total with +/- buttons"))
    story.append(bullet("<b>Storm count</b>: Automatically tracks spells cast per turn"))
    story.append(bullet("<b>Undo/Redo</b>: Made a mistake? Undo up to 50 actions"))
    story.append(bullet("<b>Save/Load</b>: Save your game state to resume later"))

    story.append(Paragraph("AI Opponent Mode", sH2))
    story.append(Paragraph(
        "Play against an AI that pilots a copy of one of your saved decks. "
        "Tap <b>Play vs AI</b> on the Playtest screen to start.", sBody))
    story.append(bullet("<b>Deck picker</b>: Choose which of your decks the AI will play"))
    story.append(bullet("<b>AI turn structure</b>: The AI untaps, draws, plays lands, casts spells (prioritizing by mana cost), and attacks with creatures"))
    story.append(bullet("<b>Combat</b>: AI blocks incoming attacks with heuristic logic (biggest blocker on biggest attacker)"))
    story.append(bullet("<b>Spell resolution</b>: AI resolves draw, life gain, damage, and destroy effects based on card text"))
    story.append(bullet("<b>Two-player board</b>: See both your board and the AI's side by side"))
    story.append(bullet("<b>Game log</b>: Full play-by-play log of all actions"))
    story.append(bullet("<b>Scan cards into the game</b>: Use the camera button to scan physical cards and add them to your hand or battlefield mid-game"))
    story.append(Spacer(1, 4))
    story.append(tip("The AI opponent is great for testing if your deck can deal with pressure. Try different decks as the AI to simulate various matchups."))

    story.append(PageBreak())

    # ════════════════════════════════════════════
    # 11. KEYWORDS, RULES, STRATEGY
    # ════════════════════════════════════════════
    story.append(Paragraph("11. Keywords, Rules & Strategy", sH1))
    story.append(hr())
    story.append(Paragraph("Keywords Glossary", sH2))
    story.append(Paragraph(
        "Find it: <b>More ... > Keywords</b>. A searchable glossary of every MTG keyword ability "
        "(Flying, Trample, Deathtouch, etc.) with clear explanations and examples. "
        "Great for new players or when you encounter an unfamiliar keyword.", sBody))

    story.append(Paragraph("Rules Reference", sH2))
    story.append(Paragraph(
        "Find it: <b>More ... > Rules</b>. Quick reference for Commander-specific rules: "
        "deck building requirements (100 cards, color identity, singleton), commander tax, "
        "commander damage, and other format-specific rulings.", sBody))

    story.append(Paragraph("Strategy Guide (per deck)", sH2))
    story.append(Paragraph(
        "Find it: <b>My Deck tab > Strategy button</b>. Unlike the general rules reference, "
        "this generates a strategy guide specific to YOUR current deck, analyzing your actual cards "
        "to suggest play patterns and win lines.", sBody))

    # ════════════════════════════════════════════
    # 12. WISHLIST
    # ════════════════════════════════════════════
    story.append(Spacer(1, 10))
    story.append(Paragraph("12. Wishlist", sH1))
    story.append(hr())
    story.append(Paragraph(
        "Find it: <b>More ... > Wishlist</b>. Track cards you want to buy. "
        "Add cards from search results, card detail modals, or AI suggestions. "
        "The wishlist shows current prices and links to buy, so you can track "
        "when a card drops to your target price.", sBody))
    story.append(bullet("<b>Price tracking</b>: See current market prices for every wishlisted card"))
    story.append(bullet("<b>Total cost</b>: Know how much your wish list would cost"))
    story.append(bullet("<b>Buy links</b>: Direct links to TCGPlayer/CardKingdom"))
    story.append(bullet("<b>Move to inventory</b>: Once purchased, move cards to your inventory"))

    # ════════════════════════════════════════════
    # 13. PODS & PLAYGROUPS
    # ════════════════════════════════════════════
    story.append(Spacer(1, 10))
    story.append(Paragraph("13. Pods & Playgroups", sH1))
    story.append(hr())
    story.append(Paragraph(
        "Find it: <b>More ... > Pods</b>. Create and manage playgroups to coordinate with "
        "your Commander friends.", sBody))
    story.append(Spacer(1, 6))
    story.append(bullet("<b>Create a pod</b>: Give it a name, invite members by username"))
    story.append(bullet("<b>Member list</b>: See who is in your playgroup"))
    story.append(bullet("<b>Game history</b>: Log completed games with winners, decks used, and notes"))
    story.append(bullet("<b>Pod stats</b>: See win rates and most played commanders in your group"))
    story.append(bullet("<b>Join pods</b>: Accept invitations from other players"))

    story.append(PageBreak())

    # ════════════════════════════════════════════
    # 14. TRADE MATCHING
    # ════════════════════════════════════════════
    story.append(Paragraph("14. Trade Matching", sH1))
    story.append(hr())
    story.append(Paragraph(
        "Find it: <b>More ... > Pods > (select a pod) > Trades</b>. "
        "The app automatically finds trade opportunities within your playgroup by "
        "matching your inventory against other members' wishlists and vice versa.", sBody))
    story.append(Spacer(1, 6))
    story.append(bullet("<b>Auto-matching</b>: The system finds cards you have that others want, and cards they have that you want"))
    story.append(bullet("<b>Propose trades</b>: Send a trade offer to another member"))
    story.append(bullet("<b>Trade history</b>: Track completed trades"))
    story.append(bullet("<b>Accept/Decline</b>: Review and respond to incoming trade proposals"))
    story.append(Spacer(1, 4))
    story.append(tip("Keep your inventory and wishlist up to date for the best trade matches. The more accurate your lists, the better the matches."))

    # ════════════════════════════════════════════
    # 15. PROFILE & SYNC
    # ════════════════════════════════════════════
    story.append(Spacer(1, 10))
    story.append(Paragraph("15. Profile & Cloud Sync", sH1))
    story.append(hr())
    story.append(Paragraph(
        "Tap the <b>Sign in</b> button in the top right corner of the header to access your profile.", sBody))
    story.append(Spacer(1, 6))
    story.append(bullet("<b>Create account</b>: Register with a username and password"))
    story.append(bullet("<b>Cloud sync</b>: Your decks, inventory, and wishlist sync to the server"))
    story.append(bullet("<b>Multi-device</b>: Access your collection from any device by signing in"))
    story.append(bullet("<b>Display name</b>: Set a display name visible to other players in your pods"))
    story.append(bullet("<b>Passcode</b>: Set a photo scan passcode for your identify API access"))

    # ════════════════════════════════════════════
    # 16. INSTALL AS APP (PWA)
    # ════════════════════════════════════════════
    story.append(Spacer(1, 10))
    story.append(Paragraph("16. Install as App (PWA)", sH1))
    story.append(hr())
    story.append(Paragraph(
        "MTG Commander KB is a Progressive Web App. After your first visit, "
        "a banner appears offering to install it on your home screen. "
        "This gives you:", sBody))
    story.append(Spacer(1, 6))
    story.append(bullet("<b>Home screen icon</b>: Launch like a native app"))
    story.append(bullet("<b>Full screen</b>: No browser toolbar taking up space"))
    story.append(bullet("<b>Faster loading</b>: App shell is cached locally"))
    story.append(bullet("<b>Works offline</b>: Core features available without internet"))
    story.append(Spacer(1, 6))

    install_data = [
        ["Platform", "How to Install"],
        ["iPhone / iPad", "Tap the Share button in Safari, then \"Add to Home Screen\""],
        ["Android", "Tap the install banner, or use Chrome menu > \"Add to Home screen\""],
        ["Desktop", "Click the install icon in the address bar, or use the browser menu"],
    ]
    install_table = Table(install_data, colWidths=[1.5*inch, 4.4*inch])
    install_table.setStyle(TableStyle([
        ('BACKGROUND', (0,0), (-1,0), PURPLE_DARK),
        ('TEXTCOLOR', (0,0), (-1,0), WHITE),
        ('FONTNAME', (0,0), (-1,0), 'Helvetica-Bold'),
        ('FONTSIZE', (0,0), (-1,-1), 9),
        ('BACKGROUND', (0,1), (-1,-1), LIGHT_BG),
        ('BOX', (0,0), (-1,-1), 0.5, BORDER),
        ('INNERGRID', (0,0), (-1,-1), 0.5, BORDER),
        ('TOPPADDING', (0,0), (-1,-1), 6),
        ('BOTTOMPADDING', (0,0), (-1,-1), 6),
        ('LEFTPADDING', (0,0), (-1,-1), 8),
        ('VALIGN', (0,0), (-1,-1), 'MIDDLE'),
    ]))
    story.append(install_table)

    story.append(PageBreak())

    # ════════════════════════════════════════════
    # QUICK REFERENCE CARD
    # ════════════════════════════════════════════
    story.append(Paragraph("Quick Reference Card", sH1))
    story.append(hr())
    story.append(Paragraph(
        "Clip this page as a cheat sheet for where to find everything.", sBody))
    story.append(Spacer(1, 8))

    ref_data = [
        ["I want to...", "Go to..."],
        ["Build a new deck", "My Deck > + New"],
        ["Import from Moxfield/Archidekt", "My Deck > Import > URL tab"],
        ["Scan physical cards with camera", "Scan tab > Live Scan button"],
        ["Find a card I need (describe it)", "My Deck > Find Card button"],
        ["Check my mana base", "My Deck > Mana button"],
        ["Find combos in my deck", "My Deck > Combos button"],
        ["Get card suggestions", "My Deck > Suggest button"],
        ["Rate my deck's power level", "My Deck > Power button"],
        ["See my deck's history", "My Deck > History button"],
        ["Practice my deck solo", "More > Playtest > Start New Game"],
        ["Play against an AI", "More > Playtest > Play vs AI"],
        ["Scan cards into an AI game", "During AI game > Camera button"],
        ["Look up a keyword", "More > Keywords"],
        ["Check Commander rules", "More > Rules"],
        ["Track cards I want to buy", "More > Wishlist"],
        ["Manage my playgroup", "More > Pods"],
        ["Find trades with friends", "More > Pods > (pod) > Trades"],
        ["Compare two cards", "Compare tab"],
        ["Share my deck", "My Deck > Share deck / Copy Deck URL"],
        ["Sync across devices", "Sign in (top right)"],
        ["Install as phone app", "Accept the install banner, or browser menu"],
    ]
    ref_table = Table(ref_data, colWidths=[2.8*inch, 3.1*inch])
    ref_table.setStyle(TableStyle([
        ('BACKGROUND', (0,0), (-1,0), PURPLE_DARK),
        ('TEXTCOLOR', (0,0), (-1,0), WHITE),
        ('FONTNAME', (0,0), (-1,0), 'Helvetica-Bold'),
        ('FONTSIZE', (0,0), (-1,-1), 9),
        ('FONTNAME', (0,1), (0,-1), 'Helvetica'),
        ('FONTNAME', (1,1), (1,-1), 'Helvetica-Bold'),
        ('TEXTCOLOR', (1,1), (1,-1), PURPLE),
        ('BACKGROUND', (0,1), (-1,-1), WHITE),
        ('ROWBACKGROUNDS', (0,1), (-1,-1), [WHITE, HexColor('#faf5ff')]),
        ('BOX', (0,0), (-1,-1), 0.5, PURPLE_LIGHT),
        ('INNERGRID', (0,0), (-1,-1), 0.5, BORDER),
        ('TOPPADDING', (0,0), (-1,-1), 4),
        ('BOTTOMPADDING', (0,0), (-1,-1), 4),
        ('LEFTPADDING', (0,0), (-1,-1), 8),
        ('VALIGN', (0,0), (-1,-1), 'MIDDLE'),
    ]))
    story.append(ref_table)
    story.append(Spacer(1, 20))
    story.append(Paragraph(
        "Questions? Feedback? Visit <b>mtg.davidsaga.com</b>",
        ParagraphStyle('end', fontName='Helvetica', fontSize=10,
            textColor=PURPLE, alignment=TA_CENTER)))

    # Build with custom footer canvas
    doc.build(story, canvasmaker=FooterCanvas)
    print("PDF generated: MTG_Commander_KB_Guide.pdf")

if __name__ == '__main__':
    build()

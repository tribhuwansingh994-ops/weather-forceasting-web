"""Interactive Tkinter desktop UI for the SkyCast Weather Forecasting App."""

import math
import threading
import tkinter as tk
from tkinter import ttk
from typing import Callable, List, Optional

from weather_app.api import (
    OpenWeatherClient,
    OpenWeatherError,
    create_sample_weather_report,
    degrees_to_compass,
    format_daylight_duration,
    format_local_time,
    format_utc_offset,
    get_weather_glyph,
)
from weather_app.config import (
    AppConfig,
    add_recent_city,
    load_config,
    save_config,
)
from weather_app.india_locations import (
    ALL_STATES_OPTION,
    get_all_states,
    get_cities_for_state,
)
from weather_app.models import DailySummary, ForecastItem, WeatherReport

# Modern Dark Slate Palette
BG_ROOT = "#0B1220"
BG_SURFACE = "#162033"
BG_CARD = "#1E2B42"
BG_CARD_HOVER = "#263654"
BG_INPUT = "#0E1729"
BORDER_SUBTLE = "#2D3E5A"
BORDER_FOCUS = "#38BDF8"
ACCENT = "#38BDF8"
ACCENT_BTN = "#0284C7"
ACCENT_BTN_ACTIVE = "#0369A1"
TEXT_PRIMARY = "#F8FAFC"
TEXT_SECONDARY = "#94A3B8"
TEXT_MUTED = "#64748B"
SUCCESS = "#22C55E"
WARNING = "#F59E0B"
ERROR = "#F87171"

QUICK_INDIAN_CITIES = [
    ("New Delhi", "New Delhi — Delhi (NCT)"),
    ("Mumbai", "Mumbai — Maharashtra"),
    ("Bengaluru", "Bengaluru — Karnataka"),
    ("Jaipur", "Jaipur — Rajasthan"),
    ("Lucknow", "Lucknow — Uttar Pradesh"),
    ("Kolkata", "Kolkata — West Bengal"),
    ("Chennai", "Chennai — Tamil Nadu"),
    ("Hyderabad", "Hyderabad — Telangana"),
    ("Shimla", "Shimla — Himachal Pradesh"),
]


class SearchableDropdown(tk.Frame):
    """Custom searchable dropdown with a crisp arrow button and reliable in-window popup."""

    _active_instances: List["SearchableDropdown"] = []

    def __init__(
        self,
        master: tk.Widget,
        values: Optional[List[str]] = None,
        initial_value: str = "",
        placeholder: str = "",
        readonly: bool = False,
        on_select: Optional[Callable[[str], None]] = None,
        on_submit: Optional[Callable[[], None]] = None,
        dropdown_height: int = 10,
    ) -> None:
        super().__init__(
            master,
            bg=BG_INPUT,
            highlightthickness=1,
            highlightbackground=BORDER_SUBTLE,
            highlightcolor=BORDER_FOCUS,
        )
        self._all_values: List[str] = list(values or [])
        self._readonly = readonly
        self._on_select = on_select
        self._on_submit = on_submit
        self._dropdown_height = dropdown_height
        self._popup: Optional[tk.Frame] = None
        self._listbox: Optional[tk.Listbox] = None
        self._suppress_filter = False
        self._global_hook_installed = False

        SearchableDropdown._active_instances.append(self)

        self.var = tk.StringVar(value=initial_value)

        self.entry = tk.Entry(
            self,
            textvariable=self.var,
            font=("Segoe UI", 11),
            bg=BG_INPUT,
            fg=TEXT_PRIMARY,
            readonlybackground=BG_INPUT,
            insertbackground=TEXT_PRIMARY,
            relief=tk.FLAT,
            bd=0,
        )
        if readonly:
            self.entry.configure(state="readonly", cursor="hand2")
        self.entry.pack(side=tk.LEFT, fill=tk.BOTH, expand=True, padx=(10, 4), pady=7)

        # Crisp vector arrow button on the right
        self.arrow_btn = tk.Canvas(
            self,
            width=36,
            height=34,
            bg=BG_CARD,
            highlightthickness=0,
            bd=0,
            cursor="hand2",
        )
        self.arrow_btn.pack(side=tk.RIGHT, fill=tk.Y)
        self._draw_arrow(hover=False)

        # Bindings
        self.arrow_btn.bind("<Button-1>", self._toggle_popup)
        self.arrow_btn.bind("<Enter>", lambda _e: self._draw_arrow(hover=True))
        self.arrow_btn.bind("<Leave>", lambda _e: self._draw_arrow(hover=False))

        if readonly:
            self.entry.bind("<Button-1>", self._toggle_popup)
        else:
            self.entry.bind("<Button-1>", self._on_editable_entry_click)
            self.entry.bind("<KeyRelease>", self._on_key_release)
            self.entry.bind("<FocusIn>", lambda _e: self.configure(highlightbackground=BORDER_FOCUS))
            self.entry.bind("<FocusOut>", lambda _e: self.configure(highlightbackground=BORDER_SUBTLE))

        self.entry.bind("<Down>", self._on_arrow_down)
        self.entry.bind("<Escape>", lambda _e: self.close_popup())
        self.entry.bind("<Return>", self._on_entry_return)

        if placeholder and not initial_value:
            self.var.set(placeholder)

    def _draw_arrow(self, hover: bool = False) -> None:
        self.arrow_btn.delete("all")
        bg = BG_CARD_HOVER if hover else BG_CARD
        self.arrow_btn.configure(bg=bg)
        w = 36
        h = 34
        self.arrow_btn.create_line(0, 4, 0, h - 4, fill=BORDER_SUBTLE, width=1)
        cx, cy = w / 2, h / 2
        arrow_color = TEXT_PRIMARY if hover else ACCENT
        self.arrow_btn.create_polygon(
            cx - 6, cy - 3,
            cx + 6, cy - 3,
            cx, cy + 5,
            fill=arrow_color,
            outline=arrow_color,
        )

    @property
    def is_open(self) -> bool:
        return self._popup is not None and self._popup.winfo_exists()

    def get(self) -> str:
        return self.var.get()

    def set(self, value: str) -> None:
        self._suppress_filter = True
        self.var.set(value)
        self._suppress_filter = False

    def set_values(self, values: List[str]) -> None:
        self._all_values = list(values)
        if self.is_open:
            self._populate_listbox(self._all_values)

    def _close_other_dropdowns(self) -> None:
        alive: List[SearchableDropdown] = []
        for inst in SearchableDropdown._active_instances:
            try:
                if inst.winfo_exists():
                    alive.append(inst)
                    if inst is not self and inst.is_open:
                        inst.close_popup()
            except tk.TclError:
                pass
        SearchableDropdown._active_instances = alive

    def _ensure_global_click_hook(self) -> None:
        top = self.winfo_toplevel()
        if not getattr(top, "_dropdown_click_hook_installed", False):
            top.bind("<Button-1>", SearchableDropdown._handle_toplevel_click, add="+")
            setattr(top, "_dropdown_click_hook_installed", True)

    @classmethod
    def _handle_toplevel_click(cls, event: tk.Event) -> None:
        widget = event.widget
        for inst in list(cls._active_instances):
            try:
                if not inst.winfo_exists() or not inst.is_open:
                    continue
            except tk.TclError:
                continue
            if not inst._widget_belongs_to_self(widget):
                inst.close_popup()

    def _widget_belongs_to_self(self, widget: Optional[tk.Misc]) -> bool:
        curr = widget
        while curr is not None:
            if curr is self or curr is self._popup:
                return True
            curr = getattr(curr, "master", None)
        return False

    def _on_editable_entry_click(self, _event: Optional[tk.Event] = None) -> None:
        if not self.is_open:
            self.open_popup(show_all=True)

    def _toggle_popup(self, _event: Optional[tk.Event] = None) -> str:
        if self.is_open:
            self.close_popup()
        else:
            self.open_popup(show_all=True)
        return "break"

    def open_popup(self, show_all: bool = False) -> None:
        self._close_other_dropdowns()
        self._ensure_global_click_hook()

        items = self._all_values if show_all else self._filtered_values()
        if not items:
            items = self._all_values

        if self.is_open:
            self._populate_listbox(items)
            if self._popup is not None:
                self._popup.lift()
            return

        top = self.winfo_toplevel()
        top.update_idletasks()
        rel_x = self.winfo_rootx() - top.winfo_rootx()
        rel_y = self.winfo_rooty() - top.winfo_rooty() + self.winfo_height() + 2
        width = max(self.winfo_width(), 240)
        popup_height = min(260, max(96, len(items) * 24 + 12))

        popup = tk.Frame(
            top,
            bg=BORDER_FOCUS,
            padx=1,
            pady=1,
        )

        inner = tk.Frame(popup, bg=BG_SURFACE)
        inner.pack(fill=tk.BOTH, expand=True)

        scrollbar = ttk.Scrollbar(inner, orient=tk.VERTICAL, style="Dark.Vertical.TScrollbar")
        scrollbar.pack(side=tk.RIGHT, fill=tk.Y)

        listbox = tk.Listbox(
            inner,
            font=("Segoe UI", 10),
            bg=BG_SURFACE,
            fg=TEXT_PRIMARY,
            selectbackground=ACCENT_BTN,
            selectforeground=TEXT_PRIMARY,
            highlightthickness=0,
            bd=0,
            activestyle="none",
            yscrollcommand=scrollbar.set,
            height=self._dropdown_height,
        )
        listbox.pack(side=tk.LEFT, fill=tk.BOTH, expand=True, padx=(4, 0), pady=4)
        scrollbar.configure(command=listbox.yview)

        self._popup = popup
        self._listbox = listbox
        self._populate_listbox(items)

        popup.place(x=rel_x, y=rel_y, width=width, height=popup_height)
        popup.lift()

        listbox.bind("<ButtonRelease-1>", self._on_listbox_click)
        listbox.bind("<Return>", self._on_listbox_return)
        listbox.bind("<Escape>", lambda _e: self.close_popup())
        listbox.bind("<MouseWheel>", self._on_listbox_mousewheel)

    def close_popup(self) -> None:
        if self._popup is not None:
            try:
                self._popup.place_forget()
                self._popup.destroy()
            except tk.TclError:
                pass
        self._popup = None
        self._listbox = None

    def _on_listbox_mousewheel(self, event: tk.Event) -> str:
        if self._listbox is not None:
            step = -1 if event.delta > 0 else 1
            self._listbox.yview_scroll(step * 2, "units")
        return "break"

    def _filtered_values(self) -> List[str]:
        query = self.var.get().strip().lower()
        if not query or self._readonly:
            return self._all_values
        starts = [v for v in self._all_values if v.lower().startswith(query)]
        contains = [v for v in self._all_values if query in v.lower() and v not in starts]
        return starts + contains

    def _populate_listbox(self, items: List[str]) -> None:
        if self._listbox is None:
            return
        self._listbox.delete(0, tk.END)
        for item in items:
            self._listbox.insert(tk.END, item)
        if items:
            # Highlight current value if present
            cur = self.var.get()
            if cur in items:
                idx = items.index(cur)
                self._listbox.selection_set(idx)
                self._listbox.see(idx)
            else:
                self._listbox.selection_set(0)

    def _on_key_release(self, event: tk.Event) -> None:
        if self._suppress_filter or event.keysym in ("Up", "Down", "Return", "Escape", "Tab"):
            return
        matches = self._filtered_values()
        if matches:
            self.open_popup(show_all=False)
        else:
            self.close_popup()

    def _on_arrow_down(self, _event: tk.Event) -> str:
        if not self.is_open:
            self.open_popup(show_all=True)
        elif self._listbox is not None and self._listbox.size() > 0:
            sel = self._listbox.curselection()
            next_idx = (sel[0] + 1) % self._listbox.size() if sel else 0
            self._listbox.selection_clear(0, tk.END)
            self._listbox.selection_set(next_idx)
            self._listbox.see(next_idx)
        return "break"

    def _on_entry_return(self, _event: tk.Event) -> str:
        if self.is_open and self._listbox is not None and self._listbox.curselection():
            # If user is picking from dropdown with keyboard
            if self._readonly:
                self._commit_listbox_selection()
                return "break"
        self.close_popup()
        if self._on_submit is not None:
            self._on_submit()
        return "break"

    def _on_listbox_click(self, _event: tk.Event) -> None:
        self._commit_listbox_selection()

    def _on_listbox_return(self, _event: tk.Event) -> None:
        self._commit_listbox_selection()

    def _commit_listbox_selection(self) -> None:
        if self._listbox is None:
            return
        sel = self._listbox.curselection()
        if not sel:
            return
        chosen = str(self._listbox.get(sel[0]))
        self.set(chosen)
        self.close_popup()
        if self._on_select is not None:
            self._on_select(chosen)


class WeatherBadgeCanvas(tk.Canvas):
    """Vector-drawn weather condition badge for crisp rendering on Windows."""

    def __init__(self, master: tk.Widget, size: int = 86, bg: str = BG_SURFACE) -> None:
        super().__init__(
            master,
            width=size,
            height=size,
            bg=bg,
            highlightthickness=0,
            bd=0,
        )
        self.size = size
        self.draw_weather("01d", "Clear")

    def draw_weather(self, icon_code: str, condition_main: str = "") -> None:
        self.delete("all")
        s = self.size
        prefix = (icon_code or "01d")[:2]
        is_night = (icon_code or "").endswith("n")

        pad = 4
        self.create_oval(
            pad, pad, s - pad, s - pad,
            fill="#12213B",
            outline="#2E4466",
            width=1.5,
        )

        if prefix == "01":
            if is_night:
                self._draw_moon(s * 0.5, s * 0.5, s * 0.22)
            else:
                self._draw_sun(s * 0.5, s * 0.5, s * 0.20)
        elif prefix == "02":
            if is_night:
                self._draw_moon(s * 0.38, s * 0.38, s * 0.14)
            else:
                self._draw_sun(s * 0.36, s * 0.38, s * 0.15)
            self._draw_cloud(s * 0.52, s * 0.58, s * 0.36, "#E2E8F0")
        elif prefix in ("03", "04"):
            self._draw_cloud(s * 0.55, s * 0.44, s * 0.30, "#94A3B8")
            self._draw_cloud(s * 0.46, s * 0.56, s * 0.38, "#E2E8F0")
        elif prefix in ("09", "10"):
            if prefix == "10" and not is_night:
                self._draw_sun(s * 0.34, s * 0.34, s * 0.13)
            self._draw_cloud(s * 0.50, s * 0.44, s * 0.36, "#CBD5E1")
            for x_off in (-0.14, 0.0, 0.14):
                x = s * (0.5 + x_off)
                self.create_line(
                    x, s * 0.62, x - 3, s * 0.76,
                    fill="#38BDF8",
                    width=2.5,
                    capstyle=tk.ROUND,
                )
        elif prefix == "11":
            self._draw_cloud(s * 0.50, s * 0.40, s * 0.36, "#94A3B8")
            self.create_polygon(
                s * 0.52, s * 0.54,
                s * 0.42, s * 0.68,
                s * 0.50, s * 0.68,
                s * 0.45, s * 0.82,
                s * 0.60, s * 0.64,
                s * 0.51, s * 0.64,
                fill="#FACC15",
                outline="#FACC15",
            )
        elif prefix == "13":
            self._draw_cloud(s * 0.50, s * 0.42, s * 0.36, "#E2E8F0")
            for x_off, y_off in ((-0.14, 0.68), (0.0, 0.74), (0.14, 0.68)):
                cx, cy = s * (0.5 + x_off), s * y_off
                self.create_oval(cx - 2.5, cy - 2.5, cx + 2.5, cy + 2.5, fill="#E0F2FE", outline="")
        elif prefix == "50":
            for y_off in (0.38, 0.50, 0.62):
                self.create_line(
                    s * 0.26, s * y_off, s * 0.74, s * y_off,
                    fill="#94A3B8",
                    width=3,
                    capstyle=tk.ROUND,
                )
        else:
            self._draw_sun(s * 0.5, s * 0.5, s * 0.18)

    def _draw_sun(self, cx: float, cy: float, r: float) -> None:
        for angle_deg in range(0, 360, 45):
            rad = math.radians(angle_deg)
            x1 = cx + math.cos(rad) * (r * 1.25)
            y1 = cy + math.sin(rad) * (r * 1.25)
            x2 = cx + math.cos(rad) * (r * 1.65)
            y2 = cy + math.sin(rad) * (r * 1.65)
            self.create_line(x1, y1, x2, y2, fill="#FBBF24", width=2.2, capstyle=tk.ROUND)
        self.create_oval(cx - r, cy - r, cx + r, cy + r, fill="#FBBF24", outline="#F59E0B", width=1.5)

    def _draw_moon(self, cx: float, cy: float, r: float) -> None:
        self.create_oval(cx - r, cy - r, cx + r, cy + r, fill="#FDE68A", outline="")
        self.create_oval(
            cx - r * 0.35, cy - r * 1.05,
            cx + r * 1.15, cy + r * 0.65,
            fill="#12213B",
            outline="",
        )

    def _draw_cloud(self, cx: float, cy: float, width: float, color: str) -> None:
        h = width * 0.52
        self.create_oval(cx - width * 0.48, cy - h * 0.3, cx - width * 0.05, cy + h * 0.5, fill=color, outline="")
        self.create_oval(cx - width * 0.25, cy - h * 0.75, cx + width * 0.28, cy + h * 0.4, fill=color, outline="")
        self.create_oval(cx + width * 0.08, cy - h * 0.35, cx + width * 0.48, cy + h * 0.5, fill=color, outline="")
        self.create_rectangle(cx - width * 0.30, cy + h * 0.05, cx + width * 0.30, cy + h * 0.5, fill=color, outline="")


class ApiKeyDialog(tk.Toplevel):
    """Modal dialog for configuring the OpenWeatherMap API key (keeps top header clean)."""

    def __init__(
        self,
        parent: tk.Widget,
        current_key: str,
        on_save: Callable[[str], None],
    ) -> None:
        super().__init__(parent)
        self.on_save = on_save
        self._show_key = False

        self.title("OpenWeather API Key Settings")
        self.geometry("480x230")
        self.resizable(False, False)
        self.configure(bg=BG_SURFACE)
        self.transient(parent.winfo_toplevel())
        self.grab_set()

        # Center over parent window
        parent.update_idletasks()
        px = parent.winfo_rootx() + (parent.winfo_width() - 480) // 2
        py = parent.winfo_rooty() + (parent.winfo_height() - 230) // 2
        self.geometry(f"+{max(40, px)}+{max(40, py)}")

        body = tk.Frame(self, bg=BG_SURFACE, padx=24, pady=20)
        body.pack(fill=tk.BOTH, expand=True)

        tk.Label(
            body,
            text="🔑 OpenWeatherMap API Key",
            font=("Segoe UI", 13, "bold"),
            fg=TEXT_PRIMARY,
            bg=BG_SURFACE,
        ).pack(anchor=tk.W)

        tk.Label(
            body,
            text="Paste your free OpenWeatherMap API key below. It is saved locally in config.json.",
            font=("Segoe UI", 9),
            fg=TEXT_SECONDARY,
            bg=BG_SURFACE,
            pady=6,
        ).pack(anchor=tk.W)

        input_row = tk.Frame(body, bg=BG_SURFACE)
        input_row.pack(fill=tk.X, pady=(6, 16))

        self.key_var = tk.StringVar(value=current_key)
        self.entry = tk.Entry(
            input_row,
            textvariable=self.key_var,
            show="•",
            font=("Consolas", 11),
            bg=BG_INPUT,
            fg=TEXT_PRIMARY,
            insertbackground=TEXT_PRIMARY,
            relief=tk.FLAT,
            highlightthickness=1,
            highlightbackground=BORDER_SUBTLE,
            highlightcolor=ACCENT,
        )
        self.entry.pack(side=tk.LEFT, fill=tk.X, expand=True, ipady=7, padx=(0, 8))
        self.entry.focus_set()

        self.btn_toggle = tk.Button(
            input_row,
            text="Show",
            font=("Segoe UI", 9, "bold"),
            bg=BG_CARD,
            fg=TEXT_PRIMARY,
            activebackground=BG_CARD_HOVER,
            activeforeground=TEXT_PRIMARY,
            bd=0,
            padx=12,
            pady=7,
            cursor="hand2",
            command=self._toggle_visibility,
        )
        self.btn_toggle.pack(side=tk.RIGHT)

        btn_row = tk.Frame(body, bg=BG_SURFACE)
        btn_row.pack(fill=tk.X)

        tk.Button(
            btn_row,
            text="Cancel",
            font=("Segoe UI", 9, "bold"),
            bg=BG_CARD,
            fg=TEXT_SECONDARY,
            activebackground=BG_CARD_HOVER,
            activeforeground=TEXT_PRIMARY,
            bd=0,
            padx=16,
            pady=8,
            cursor="hand2",
            command=self.destroy,
        ).pack(side=tk.RIGHT, padx=(8, 0))

        tk.Button(
            btn_row,
            text="Save Key",
            font=("Segoe UI", 9, "bold"),
            bg=ACCENT_BTN,
            fg=TEXT_PRIMARY,
            activebackground=ACCENT_BTN_ACTIVE,
            activeforeground=TEXT_PRIMARY,
            bd=0,
            padx=18,
            pady=8,
            cursor="hand2",
            command=self._save,
        ).pack(side=tk.RIGHT)

        self.entry.bind("<Return>", lambda _e: self._save())
        self.bind("<Escape>", lambda _e: self.destroy())

    def _toggle_visibility(self) -> None:
        self._show_key = not self._show_key
        self.entry.configure(show="" if self._show_key else "•")
        self.btn_toggle.configure(text="Hide" if self._show_key else "Show")

    def _save(self) -> None:
        self.on_save(self.key_var.get().strip())
        self.destroy()


class WeatherApp(tk.Tk):
    """Main application window for SkyCast Weather Forecast."""

    def __init__(self, client: Optional[OpenWeatherClient] = None) -> None:
        super().__init__()
        self.client = client or OpenWeatherClient()
        self.config_data: AppConfig = load_config()
        self.current_report: Optional[WeatherReport] = None
        self.is_sample_mode: bool = False
        self.selected_day_index: Optional[int] = None
        self._is_loading: bool = False
        self._scroll_remainder: int = 0

        self.title("SkyCast — India & Global Weather Forecast")
        self.geometry("1080x800")
        self.minsize(880, 640)
        self.configure(bg=BG_ROOT)

        self._configure_ttk_styles()
        self._build_layout()
        self._bind_events()

        if self.config_data.api_key:
            self._set_status(
                "Ready — Select any Indian State or City above and click 'Search Weather'.",
                TEXT_SECONDARY,
            )
            self._render_empty_state()
        else:
            self._set_status(
                "Tip: Click '⚙ API Key' in the header to set your OpenWeather key, or try 'Preview Sample'.",
                WARNING,
            )
            self._render_empty_state()

    def _configure_ttk_styles(self) -> None:
        style = ttk.Style(self)
        try:
            style.theme_use("clam")
        except tk.TclError:
            pass

        style.configure(
            "Dark.Vertical.TScrollbar",
            background=BG_CARD_HOVER,
            troughcolor=BG_ROOT,
            bordercolor=BG_ROOT,
            arrowcolor=ACCENT,
            gripcount=0,
            width=12,
        )
        style.map(
            "Dark.Vertical.TScrollbar",
            background=[("active", ACCENT_BTN), ("!disabled", BG_CARD_HOVER)],
        )

    def _build_layout(self) -> None:
        # --- FIXED TOP HEADER (Clean: No API key input box cluttering top) ---
        header = tk.Frame(self, bg=BG_SURFACE, padx=24, pady=12)
        header.pack(side=tk.TOP, fill=tk.X)

        title_block = tk.Frame(header, bg=BG_SURFACE)
        title_block.pack(side=tk.LEFT)

        tk.Label(
            title_block,
            text="🌤️ SkyCast Weather",
            font=("Segoe UI", 17, "bold"),
            fg=TEXT_PRIMARY,
            bg=BG_SURFACE,
        ).pack(side=tk.LEFT)

        tk.Label(
            title_block,
            text="  •  All Indian States & Cities Forecast",
            font=("Segoe UI", 10),
            fg=TEXT_SECONDARY,
            bg=BG_SURFACE,
        ).pack(side=tk.LEFT, pady=(3, 0))

        # Right-side header actions: Settings (API Key) + Preview + Unit toggle
        header_actions = tk.Frame(header, bg=BG_SURFACE)
        header_actions.pack(side=tk.RIGHT)

        self.btn_api_settings = tk.Button(
            header_actions,
            text="⚙ API Key",
            font=("Segoe UI", 9, "bold"),
            bg=BG_CARD,
            fg=ACCENT if not self.config_data.api_key else TEXT_PRIMARY,
            activebackground=BG_CARD_HOVER,
            activeforeground=TEXT_PRIMARY,
            bd=0,
            padx=12,
            pady=6,
            cursor="hand2",
            command=self._open_api_key_dialog,
        )
        self.btn_api_settings.pack(side=tk.LEFT, padx=(0, 8))

        self.btn_sample = tk.Button(
            header_actions,
            text="Preview Sample",
            font=("Segoe UI", 9),
            bg=BG_CARD,
            fg=TEXT_SECONDARY,
            activebackground=BG_CARD_HOVER,
            activeforeground=TEXT_PRIMARY,
            bd=0,
            padx=12,
            pady=6,
            cursor="hand2",
            command=self._load_sample_preview,
        )
        self.btn_sample.pack(side=tk.LEFT, padx=(0, 10))

        unit_frame = tk.Frame(
            header_actions,
            bg=BG_INPUT,
            padx=3,
            pady=3,
            highlightbackground=BORDER_SUBTLE,
            highlightthickness=1,
        )
        unit_frame.pack(side=tk.LEFT)

        self.btn_metric = tk.Button(
            unit_frame,
            text="°C",
            font=("Segoe UI", 9, "bold"),
            bd=0,
            padx=11,
            pady=4,
            cursor="hand2",
            command=lambda: self._switch_units("metric"),
        )
        self.btn_metric.pack(side=tk.LEFT)

        self.btn_imperial = tk.Button(
            unit_frame,
            text="°F",
            font=("Segoe UI", 9, "bold"),
            bd=0,
            padx=11,
            pady=4,
            cursor="hand2",
            command=lambda: self._switch_units("imperial"),
        )
        self.btn_imperial.pack(side=tk.LEFT)
        self._refresh_unit_buttons()

        tk.Frame(self, bg=BORDER_SUBTLE, height=1).pack(side=tk.TOP, fill=tk.X)

        # --- FIXED SEARCH BAR (State Dropdown + City Dropdown + Search Button) ---
        search_panel = tk.Frame(self, bg=BG_SURFACE, padx=24, pady=14)
        search_panel.pack(side=tk.TOP, fill=tk.X)

        controls_row = tk.Frame(search_panel, bg=BG_SURFACE)
        controls_row.pack(fill=tk.X)

        # Part 1A: Select State / UT (All 28 States + 8 UTs + International)
        state_col = tk.Frame(controls_row, bg=BG_SURFACE)
        state_col.pack(side=tk.LEFT, fill=tk.X, expand=True, padx=(0, 10))

        tk.Label(
            state_col,
            text="SELECT STATE / UT",
            font=("Segoe UI", 8, "bold"),
            fg=ACCENT,
            bg=BG_SURFACE,
        ).pack(anchor=tk.W, pady=(0, 4))

        all_states = get_all_states()
        self.state_dropdown = SearchableDropdown(
            state_col,
            values=all_states,
            initial_value=ALL_STATES_OPTION,
            readonly=True,
            on_select=self._on_state_selected,
            dropdown_height=12,
        )
        self.state_dropdown.pack(fill=tk.X)

        # Part 1B: Select or Type City (All Indian cities filtered by State)
        city_col = tk.Frame(controls_row, bg=BG_SURFACE)
        city_col.pack(side=tk.LEFT, fill=tk.X, expand=True, padx=(0, 12))

        tk.Label(
            city_col,
            text="SELECT OR TYPE CITY (ALL INDIA CITIES)",
            font=("Segoe UI", 8, "bold"),
            fg=ACCENT,
            bg=BG_SURFACE,
        ).pack(anchor=tk.W, pady=(0, 4))

        initial_cities = self._build_city_dropdown_values(ALL_STATES_OPTION)
        default_city = "New Delhi — Delhi (NCT)"
        if default_city not in initial_cities and initial_cities:
            default_city = initial_cities[0]

        self.city_dropdown = SearchableDropdown(
            city_col,
            values=initial_cities,
            initial_value=default_city,
            readonly=False,
            on_select=lambda _v: self._on_city_chosen(),
            on_submit=self.search_weather,
            dropdown_height=12,
        )
        self.city_dropdown.pack(fill=tk.X)

        # Part 2: Search Button
        btn_col = tk.Frame(controls_row, bg=BG_SURFACE)
        btn_col.pack(side=tk.RIGHT, anchor=tk.S)

        self.btn_search = tk.Button(
            btn_col,
            text="🔍  Search Weather",
            font=("Segoe UI", 11, "bold"),
            bg=ACCENT_BTN,
            fg=TEXT_PRIMARY,
            activebackground=ACCENT_BTN_ACTIVE,
            activeforeground=TEXT_PRIMARY,
            disabledforeground="#CBD5E1",
            bd=0,
            padx=22,
            pady=9,
            cursor="hand2",
            command=self.search_weather,
        )
        self.btn_search.pack(side=tk.BOTTOM)

        # Quick Indian Cities Chips
        chips_row = tk.Frame(search_panel, bg=BG_SURFACE)
        chips_row.pack(fill=tk.X, pady=(10, 0))

        tk.Label(
            chips_row,
            text="Popular India:",
            font=("Segoe UI", 9),
            fg=TEXT_MUTED,
            bg=BG_SURFACE,
        ).pack(side=tk.LEFT, padx=(0, 8))

        for short_name, full_label in QUICK_INDIAN_CITIES:
            chip = tk.Button(
                chips_row,
                text=short_name,
                font=("Segoe UI", 8, "bold"),
                bg=BG_CARD,
                fg=TEXT_SECONDARY,
                activebackground=ACCENT_BTN,
                activeforeground=TEXT_PRIMARY,
                bd=0,
                padx=10,
                pady=4,
                cursor="hand2",
                command=lambda lbl=full_label: self._on_quick_city_click(lbl),
            )
            chip.pack(side=tk.LEFT, padx=(0, 6))

        # Status Bar
        status_bar = tk.Frame(self, bg="#10192B", padx=24, pady=6)
        status_bar.pack(side=tk.TOP, fill=tk.X)
        self.status_label = tk.Label(
            status_bar,
            text="",
            font=("Segoe UI", 9),
            fg=TEXT_SECONDARY,
            bg="#10192B",
            anchor=tk.W,
        )
        self.status_label.pack(fill=tk.X)

        tk.Frame(self, bg=BORDER_SUBTLE, height=1).pack(side=tk.TOP, fill=tk.X)

        # --- FIXED SUBTLE FOOTER (frames the scrollable middle area) ---
        footer = tk.Frame(self, bg=BG_SURFACE, padx=24, pady=6)
        footer.pack(side=tk.BOTTOM, fill=tk.X)
        tk.Label(
            footer,
            text="Scroll inside the middle panel • Click any day in the 5-day forecast for its 3-hour breakdown",
            font=("Segoe UI", 8),
            fg=TEXT_MUTED,
            bg=BG_SURFACE,
        ).pack(side=tk.LEFT)

        tk.Frame(self, bg=BORDER_SUBTLE, height=1).pack(side=tk.BOTTOM, fill=tk.X)

        # --- MIDDLE SCROLLABLE VIEWPORT ("ui beech me se scroll ho") ---
        self.middle_container = tk.Frame(self, bg=BG_ROOT)
        self.middle_container.pack(side=tk.TOP, fill=tk.BOTH, expand=True)

        self.canvas = tk.Canvas(
            self.middle_container,
            bg=BG_ROOT,
            highlightthickness=0,
            bd=0,
        )
        self.scrollbar = ttk.Scrollbar(
            self.middle_container,
            orient=tk.VERTICAL,
            command=self.canvas.yview,
            style="Dark.Vertical.TScrollbar",
        )
        self.canvas.configure(yscrollcommand=self.scrollbar.set)

        self.scrollbar.pack(side=tk.RIGHT, fill=tk.Y, padx=(0, 2), pady=4)
        self.canvas.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)

        self.dashboard = tk.Frame(self.canvas, bg=BG_ROOT, padx=24, pady=18)
        self.dashboard_window = self.canvas.create_window(
            (0, 0),
            window=self.dashboard,
            anchor=tk.NW,
        )

    def _bind_events(self) -> None:
        self.dashboard.bind("<Configure>", self._update_scrollregion)
        self.canvas.bind("<Configure>", self._on_canvas_resize)
        self.bind_all("<MouseWheel>", self._on_mousewheel)

    def _on_canvas_resize(self, event: tk.Event) -> None:
        self.canvas.itemconfigure(self.dashboard_window, width=event.width)
        self._update_scrollregion()

    def _update_scrollregion(self, _event: Optional[tk.Event] = None) -> None:
        bbox = self.canvas.bbox("all")
        if bbox is None:
            return
        canvas_h = self.canvas.winfo_height()
        content_w = bbox[2]
        content_h = max(bbox[3], canvas_h)
        self.canvas.configure(scrollregion=(0, 0, content_w, content_h))

    def _is_pointer_inside_middle(self, event: tk.Event) -> bool:
        try:
            widget = self.winfo_containing(event.x_root, event.y_root)
        except Exception:
            widget = event.widget
        curr = widget
        while curr is not None:
            if curr is self.middle_container:
                return True
            curr = getattr(curr, "master", None)
        return False

    def _on_mousewheel(self, event: tk.Event) -> None:
        # Never scroll the middle dashboard if either dropdown list is open
        if self.state_dropdown.is_open or self.city_dropdown.is_open:
            return
        # Only scroll when pointer is inside the middle scrollable section
        if not self._is_pointer_inside_middle(event):
            return
        bbox = self.canvas.bbox("all")
        if bbox is None or bbox[3] <= self.canvas.winfo_height():
            return

        # Support both standard mouse wheel (delta=±120) and precision trackpads (smaller deltas)
        self._scroll_remainder += event.delta
        if abs(self._scroll_remainder) >= 40:
            units = -int(self._scroll_remainder / 40)
            self._scroll_remainder = 0
            self.canvas.yview_scroll(units, "units")

    def _build_city_dropdown_values(self, state: str) -> List[str]:
        entries = get_cities_for_state(state)
        labels = [e.display_label for e in entries]
        if state == ALL_STATES_OPTION and self.config_data.recent_cities:
            seen = set()
            merged: List[str] = []
            for item in [*self.config_data.recent_cities, *labels]:
                key = item.lower()
                if key not in seen:
                    seen.add(key)
                    merged.append(item)
            return merged
        return labels

    def _on_state_selected(self, chosen_state: str) -> None:
        city_labels = self._build_city_dropdown_values(chosen_state)
        self.city_dropdown.set_values(city_labels)
        if city_labels:
            self.city_dropdown.set(city_labels[0])
        self._set_status(
            f"Showing {len(city_labels)} cities for {chosen_state}. Select a city and click 'Search Weather'.",
            TEXT_SECONDARY,
        )

    def _on_city_chosen(self) -> None:
        if self.config_data.api_key:
            self.search_weather()

    def _open_api_key_dialog(self, search_after_save: bool = False) -> None:
        def handle_save(new_key: str) -> None:
            self.config_data.api_key = new_key
            save_config(self.config_data)
            self.btn_api_settings.configure(
                fg=ACCENT if not new_key else TEXT_PRIMARY
            )
            if new_key:
                self._set_status("OpenWeather API key saved.", SUCCESS)
                if search_after_save and self.city_dropdown.get().strip():
                    self.search_weather()
            else:
                self._set_status("API key cleared.", WARNING)

        ApiKeyDialog(self, self.config_data.api_key, handle_save)

    def _refresh_unit_buttons(self) -> None:
        if self.config_data.units == "metric":
            self.btn_metric.configure(bg=ACCENT_BTN, fg=TEXT_PRIMARY)
            self.btn_imperial.configure(bg=BG_INPUT, fg=TEXT_SECONDARY)
        else:
            self.btn_metric.configure(bg=BG_INPUT, fg=TEXT_SECONDARY)
            self.btn_imperial.configure(bg=ACCENT_BTN, fg=TEXT_PRIMARY)

    def _switch_units(self, units: str) -> None:
        if self.config_data.units == units:
            return
        self.config_data.units = units
        save_config(self.config_data)
        self._refresh_unit_buttons()

        if self.is_sample_mode:
            self._load_sample_preview()
        elif self.current_report is not None and self.config_data.api_key.strip():
            self.search_weather()

    def _on_quick_city_click(self, city_label: str) -> None:
        self.state_dropdown.set(ALL_STATES_OPTION)
        self.city_dropdown.set_values(self._build_city_dropdown_values(ALL_STATES_OPTION))
        self.city_dropdown.set(city_label)
        if self.config_data.api_key.strip():
            self.search_weather()
        else:
            self._set_status(
                f"Selected '{city_label}'. Set your OpenWeather key via '⚙ API Key' or click 'Preview Sample'.",
                WARNING,
            )

    def _set_status(self, message: str, color: str = TEXT_SECONDARY) -> None:
        self.status_label.configure(text=message, fg=color)

    def _set_loading(self, loading: bool) -> None:
        self._is_loading = loading
        if loading:
            self.btn_search.configure(state=tk.DISABLED, text="Searching...")
        else:
            self.btn_search.configure(state=tk.NORMAL, text="🔍  Search Weather")

    def search_weather(self) -> None:
        """Validate city & API key and fetch live weather data asynchronously."""
        if self._is_loading:
            return

        self.state_dropdown.close_popup()
        self.city_dropdown.close_popup()

        city = self.city_dropdown.get().strip()
        api_key = self.config_data.api_key.strip()
        units = self.config_data.units

        if not city:
            self._set_status("Please select or enter a city name.", ERROR)
            self.city_dropdown.entry.focus_set()
            return

        if not api_key:
            self._set_status(
                "OpenWeather API key is required. Enter your key in the popup to search.",
                WARNING,
            )
            self._open_api_key_dialog(search_after_save=True)
            return

        self._set_loading(True)
        self._set_status(f"Fetching complete weather details for '{city}'...", ACCENT)

        def worker() -> None:
            try:
                report = self.client.fetch_weather_report(city, api_key, units=units)
                self.after(0, lambda: self._on_fetch_success(report, city))
            except OpenWeatherError as exc:
                self.after(0, lambda err=str(exc): self._on_fetch_error(err))
            except Exception as exc:  # pragma: no cover
                self.after(0, lambda err=str(exc): self._on_fetch_error(f"Unexpected error: {err}"))

        threading.Thread(target=worker, daemon=True).start()

    def _on_fetch_success(self, report: WeatherReport, searched_query: str) -> None:
        self._set_loading(False)
        self.is_sample_mode = False
        self.selected_day_index = None
        self.current_report = report

        canonical_label = (
            f"{report.current.city}, {report.current.country}"
            if report.current.country
            else report.current.city
        )
        self.config_data.recent_cities = add_recent_city(
            self.config_data.recent_cities,
            searched_query if "—" in searched_query else canonical_label,
        )
        save_config(self.config_data)
        self.city_dropdown.set_values(
            self._build_city_dropdown_values(self.state_dropdown.get())
        )

        self.render_weather_report(report)
        self.canvas.yview_moveto(0)
        self._set_status(
            f"Loaded live weather for {canonical_label} ({format_utc_offset(report.current.timezone_offset)}).",
            SUCCESS,
        )

    def _on_fetch_error(self, message: str) -> None:
        self._set_loading(False)
        self._set_status(message, ERROR)

    def _load_sample_preview(self) -> None:
        city_label = self.city_dropdown.get().strip() or "New Delhi — Delhi (NCT)"
        clean_city = city_label.split("—")[0].strip()
        self.is_sample_mode = True
        self.selected_day_index = None
        report = create_sample_weather_report(city=f"{clean_city}, IN", units=self.config_data.units)
        self.current_report = report
        self.render_weather_report(report)
        self.canvas.yview_moveto(0)
        self._set_status(
            "Showing sample preview data. Click '⚙ API Key' to add your OpenWeather key for live forecasts.",
            WARNING,
        )

    def _clear_dashboard(self) -> None:
        for child in self.dashboard.winfo_children():
            child.destroy()

    def _render_empty_state(self) -> None:
        self._clear_dashboard()
        card = tk.Frame(
            self.dashboard,
            bg=BG_SURFACE,
            padx=28,
            pady=30,
            highlightbackground=BORDER_SUBTLE,
            highlightthickness=1,
        )
        card.pack(fill=tk.X, pady=6)

        tk.Label(
            card,
            text="🇮🇳  Explore Weather Across Every Indian State & City",
            font=("Segoe UI", 15, "bold"),
            fg=TEXT_PRIMARY,
            bg=BG_SURFACE,
        ).pack(anchor=tk.W)

        tk.Label(
            card,
            text=(
                "• Use 'Select State / UT' to filter across all 28 States and 8 Union Territories of India (or keep All States).\n"
                "• Use the City dropdown (click the ▼ arrow or type to filter live) to pick any Indian city.\n"
                "• Click 'Search Weather' for full atmospheric metrics, 3-hour intervals, and a 5-day forecast.\n"
                "• Manage your OpenWeatherMap key cleanly anytime from '⚙ API Key' in the header."
            ),
            font=("Segoe UI", 10),
            fg=TEXT_SECONDARY,
            bg=BG_SURFACE,
            justify=tk.LEFT,
            pady=12,
        ).pack(anchor=tk.W)

        tk.Button(
            card,
            text="Preview UI with Sample Data",
            font=("Segoe UI", 10, "bold"),
            bg=ACCENT_BTN,
            fg=TEXT_PRIMARY,
            activebackground=ACCENT_BTN_ACTIVE,
            activeforeground=TEXT_PRIMARY,
            bd=0,
            padx=18,
            pady=9,
            cursor="hand2",
            command=self._load_sample_preview,
        ).pack(anchor=tk.W, pady=(4, 0))

    def render_weather_report(self, report: WeatherReport) -> None:
        """Render complete weather details, hourly strip, and 5-day forecast."""
        self._clear_dashboard()
        c = report.current
        temp_unit = "°F" if report.units == "imperial" else "°C"
        speed_unit = "mph" if report.units == "imperial" else "m/s"

        # --- Hero Current Weather Card ---
        hero = tk.Frame(
            self.dashboard,
            bg=BG_SURFACE,
            padx=24,
            pady=20,
            highlightbackground=BORDER_SUBTLE,
            highlightthickness=1,
        )
        hero.pack(fill=tk.X, pady=(0, 16))

        left_hero = tk.Frame(hero, bg=BG_SURFACE)
        left_hero.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)

        location_title = f"{c.city}, {c.country}" if c.country else c.city
        tk.Label(
            left_hero,
            text=location_title,
            font=("Segoe UI", 22, "bold"),
            fg=TEXT_PRIMARY,
            bg=BG_SURFACE,
        ).pack(anchor=tk.W)

        observed_local = format_local_time(c.observed_utc, c.timezone_offset, "%a, %b %d • %I:%M %p")
        tk.Label(
            left_hero,
            text=f"Local Time: {observed_local} ({format_utc_offset(c.timezone_offset)})",
            font=("Segoe UI", 10),
            fg=TEXT_SECONDARY,
            bg=BG_SURFACE,
        ).pack(anchor=tk.W, pady=(2, 14))

        temp_row = tk.Frame(left_hero, bg=BG_SURFACE)
        temp_row.pack(anchor=tk.W)

        badge = WeatherBadgeCanvas(temp_row, size=86, bg=BG_SURFACE)
        badge.draw_weather(c.icon_code, c.condition_main)
        badge.pack(side=tk.LEFT, padx=(0, 18))

        temp_text_block = tk.Frame(temp_row, bg=BG_SURFACE)
        temp_text_block.pack(side=tk.LEFT)

        tk.Label(
            temp_text_block,
            text=f"{c.temperature:.1f}{temp_unit}",
            font=("Segoe UI", 38, "bold"),
            fg=TEXT_PRIMARY,
            bg=BG_SURFACE,
        ).pack(anchor=tk.W)

        tk.Label(
            temp_text_block,
            text=f"{c.condition_description}",
            font=("Segoe UI", 13, "bold"),
            fg=ACCENT,
            bg=BG_SURFACE,
        ).pack(anchor=tk.W)

        right_hero = tk.Frame(
            hero,
            bg=BG_CARD,
            padx=18,
            pady=14,
            highlightbackground=BORDER_SUBTLE,
            highlightthickness=1,
        )
        right_hero.pack(side=tk.RIGHT, anchor=tk.CENTER)

        hero_stats = [
            ("Feels Like", f"{c.feels_like:.1f}{temp_unit}"),
            ("Day Range", f"{c.temp_min:.1f}{temp_unit}  /  {c.temp_max:.1f}{temp_unit}"),
            ("Humidity", f"{c.humidity}%"),
            ("Wind", f"{c.wind_speed:.1f} {speed_unit} ({degrees_to_compass(c.wind_deg)})"),
        ]
        for label_txt, val_txt in hero_stats:
            row = tk.Frame(right_hero, bg=BG_CARD)
            row.pack(fill=tk.X, pady=3)
            tk.Label(
                row,
                text=label_txt,
                font=("Segoe UI", 9),
                fg=TEXT_SECONDARY,
                bg=BG_CARD,
                width=12,
                anchor=tk.W,
            ).pack(side=tk.LEFT)
            tk.Label(
                row,
                text=val_txt,
                font=("Segoe UI", 10, "bold"),
                fg=TEXT_PRIMARY,
                bg=BG_CARD,
                anchor=tk.E,
            ).pack(side=tk.RIGHT, padx=(12, 0))

        # --- Complete Weather Details Grid (8 Cards) ---
        tk.Label(
            self.dashboard,
            text="COMPLETE WEATHER DETAILS",
            font=("Segoe UI", 9, "bold"),
            fg=ACCENT,
            bg=BG_ROOT,
        ).pack(anchor=tk.W, pady=(0, 8))

        grid_frame = tk.Frame(self.dashboard, bg=BG_ROOT)
        grid_frame.pack(fill=tk.X, pady=(0, 18))
        for col in range(4):
            grid_frame.columnconfigure(col, weight=1, uniform="metrics")

        if c.visibility_meters is not None:
            if report.units == "imperial":
                vis_val = f"{c.visibility_meters / 1609.34:.1f} mi"
            else:
                vis_val = f"{c.visibility_meters / 1000:.1f} km"
        else:
            vis_val = "N/A"

        humidity_hint = (
            "Dry air" if c.humidity < 30 else "Comfortable" if c.humidity <= 60 else "Humid"
        )
        wind_sub = f"Dir: {degrees_to_compass(c.wind_deg)}"
        if c.wind_deg is not None:
            wind_sub += f" ({c.wind_deg}°)"
        if c.wind_gust is not None:
            wind_sub += f" • Gust {c.wind_gust:.1f}"

        pressure_sub = "Atmospheric"
        if c.sea_level is not None and c.ground_level is not None:
            pressure_sub = f"Sea {c.sea_level} • Grnd {c.ground_level}"

        sunrise_str = format_local_time(c.sunrise_utc, c.timezone_offset) if c.sunrise_utc else "N/A"
        sunset_str = format_local_time(c.sunset_utc, c.timezone_offset) if c.sunset_utc else "N/A"
        daylight_str = format_daylight_duration(c.sunrise_utc, c.sunset_utc)

        precip_val = "None (1h)"
        precip_sub = "No active rain/snow"
        if c.rain_1h_mm is not None:
            precip_val = f"{c.rain_1h_mm:.1f} mm"
            precip_sub = "Rainfall (last 1h)"
        elif c.snow_1h_mm is not None:
            precip_val = f"{c.snow_1h_mm:.1f} mm"
            precip_sub = "Snowfall (last 1h)"
        elif report.hourly_forecasts:
            next_pop = round(report.hourly_forecasts[0].pop * 100)
            precip_val = f"{next_pop}% chance"
            precip_sub = "Next 3-hour window"

        metrics = [
            ("💧 Humidity", f"{c.humidity}%", humidity_hint),
            ("💨 Wind", f"{c.wind_speed:.1f} {speed_unit}", wind_sub),
            ("🧭 Pressure", f"{c.pressure} hPa", pressure_sub),
            ("👁️ Visibility", vis_val, "Horizontal clarity"),
            ("☁️ Cloudiness", f"{c.clouds_pct}%", "Total sky cloud cover"),
            ("🌅 Sun Cycle", f"{sunrise_str}", f"Sunset {sunset_str} ({daylight_str})"),
            ("📍 Coordinates", f"{c.latitude:.2f}, {c.longitude:.2f}", format_utc_offset(c.timezone_offset)),
            ("🌧️ Precipitation", precip_val, precip_sub),
        ]

        for idx, (title, value, subtitle) in enumerate(metrics):
            r, col = divmod(idx, 4)
            card = tk.Frame(
                grid_frame,
                bg=BG_SURFACE,
                padx=14,
                pady=12,
                highlightbackground=BORDER_SUBTLE,
                highlightthickness=1,
            )
            card.grid(
                row=r,
                column=col,
                sticky="nsew",
                padx=(0 if col == 0 else 6, 0 if col == 3 else 6),
                pady=(0 if r == 0 else 6, 0 if r == 1 else 6),
            )
            tk.Label(
                card,
                text=title,
                font=("Segoe UI", 9, "bold"),
                fg=TEXT_SECONDARY,
                bg=BG_SURFACE,
            ).pack(anchor=tk.W)
            tk.Label(
                card,
                text=value,
                font=("Segoe UI", 15, "bold"),
                fg=TEXT_PRIMARY,
                bg=BG_SURFACE,
            ).pack(anchor=tk.W, pady=(4, 2))
            tk.Label(
                card,
                text=subtitle,
                font=("Segoe UI", 8),
                fg=TEXT_MUTED,
                bg=BG_SURFACE,
            ).pack(anchor=tk.W)

        self._render_hourly_section(report)
        self._render_daily_section(report)
        self.dashboard.update_idletasks()
        self._update_scrollregion()

    def _render_hourly_section(self, report: WeatherReport) -> None:
        temp_unit = "°F" if report.units == "imperial" else "°C"
        tz_offset = report.current.timezone_offset

        if (
            self.selected_day_index is not None
            and 0 <= self.selected_day_index < len(report.daily_forecasts)
        ):
            chosen_day = report.daily_forecasts[self.selected_day_index]
            items: List[ForecastItem] = chosen_day.hourly_items
            section_title = f"3-HOUR BREAKDOWN — {chosen_day.day_label.upper()}"
        else:
            items = report.hourly_forecasts[:8]
            section_title = "NEXT 24 HOURS (3-HOUR FORECAST)"

        header_row = tk.Frame(self.dashboard, bg=BG_ROOT)
        header_row.pack(fill=tk.X, pady=(0, 8))

        tk.Label(
            header_row,
            text=section_title,
            font=("Segoe UI", 9, "bold"),
            fg=ACCENT,
            bg=BG_ROOT,
        ).pack(side=tk.LEFT)

        if self.selected_day_index is not None:
            tk.Button(
                header_row,
                text="Show Next 24h",
                font=("Segoe UI", 8, "bold"),
                bg=BG_CARD,
                fg=TEXT_PRIMARY,
                bd=0,
                padx=10,
                pady=2,
                cursor="hand2",
                command=lambda: self._select_day(None),
            ).pack(side=tk.RIGHT)

        strip = tk.Frame(self.dashboard, bg=BG_ROOT)
        strip.pack(fill=tk.X, pady=(0, 18))

        if not items:
            tk.Label(
                strip,
                text="No hourly forecast intervals returned.",
                font=("Segoe UI", 10),
                fg=TEXT_MUTED,
                bg=BG_ROOT,
            ).pack(anchor=tk.W)
            return

        shown = items[:8]
        for idx, item in enumerate(shown):
            strip.columnconfigure(idx, weight=1, uniform="hourly")
            cell = tk.Frame(
                strip,
                bg=BG_SURFACE,
                padx=8,
                pady=10,
                highlightbackground=BORDER_SUBTLE,
                highlightthickness=1,
            )
            cell.grid(
                row=0,
                column=idx,
                sticky="nsew",
                padx=(0 if idx == 0 else 4, 0 if idx == len(shown) - 1 else 4),
            )
            time_txt = format_local_time(item.dt_utc, tz_offset, "%I %p")
            glyph = get_weather_glyph(item.icon_code, item.condition_main)
            pop_pct = round(item.pop * 100)

            tk.Label(
                cell,
                text=time_txt,
                font=("Segoe UI", 9, "bold"),
                fg=TEXT_SECONDARY,
                bg=BG_SURFACE,
            ).pack()
            tk.Label(
                cell,
                text=glyph,
                font=("Segoe UI", 18),
                fg=TEXT_PRIMARY,
                bg=BG_SURFACE,
            ).pack(pady=4)
            tk.Label(
                cell,
                text=f"{item.temperature:.0f}{temp_unit}",
                font=("Segoe UI", 12, "bold"),
                fg=TEXT_PRIMARY,
                bg=BG_SURFACE,
            ).pack()
            tk.Label(
                cell,
                text=f"💧 {pop_pct}%",
                font=("Segoe UI", 8),
                fg=ACCENT if pop_pct >= 30 else TEXT_MUTED,
                bg=BG_SURFACE,
            ).pack(pady=(2, 0))

    def _render_daily_section(self, report: WeatherReport) -> None:
        temp_unit = "°F" if report.units == "imperial" else "°C"
        speed_unit = "mph" if report.units == "imperial" else "m/s"

        tk.Label(
            self.dashboard,
            text="5-DAY FORECAST (CLICK A DAY FOR HOURLY BREAKDOWN)",
            font=("Segoe UI", 9, "bold"),
            fg=ACCENT,
            bg=BG_ROOT,
        ).pack(anchor=tk.W, pady=(0, 8))

        daily_box = tk.Frame(
            self.dashboard,
            bg=BG_SURFACE,
            padx=12,
            pady=8,
            highlightbackground=BORDER_SUBTLE,
            highlightthickness=1,
        )
        daily_box.pack(fill=tk.X, pady=(0, 12))

        days: List[DailySummary] = report.daily_forecasts
        if not days:
            tk.Label(
                daily_box,
                text="No multi-day forecast data available.",
                font=("Segoe UI", 10),
                fg=TEXT_MUTED,
                bg=BG_SURFACE,
                pady=12,
            ).pack(anchor=tk.W)
            return

        global_min = min(d.temp_min for d in days)
        global_max = max(d.temp_max for d in days)
        temp_span = max(global_max - global_min, 1.0)

        for idx, day in enumerate(days):
            is_selected = self.selected_day_index == idx
            row_bg = BG_CARD_HOVER if is_selected else BG_SURFACE
            row = tk.Frame(
                daily_box,
                bg=row_bg,
                padx=12,
                pady=10,
                cursor="hand2",
            )
            row.pack(fill=tk.X, pady=2)

            glyph = get_weather_glyph(day.icon_code, day.condition_main)

            tk.Label(
                row,
                text=day.day_label,
                font=("Segoe UI", 10, "bold"),
                fg=ACCENT if is_selected else TEXT_PRIMARY,
                bg=row_bg,
                width=18,
                anchor=tk.W,
            ).pack(side=tk.LEFT)

            tk.Label(
                row,
                text=f"{glyph}  {day.condition_description}",
                font=("Segoe UI", 10),
                fg=TEXT_PRIMARY,
                bg=row_bg,
                width=24,
                anchor=tk.W,
            ).pack(side=tk.LEFT)

            tk.Label(
                row,
                text=f"💧 {day.max_pop_pct}%   •   Hum {day.avg_humidity}%   •   💨 {day.avg_wind_speed:.1f} {speed_unit}",
                font=("Segoe UI", 9),
                fg=TEXT_SECONDARY,
                bg=row_bg,
                width=30,
                anchor=tk.W,
            ).pack(side=tk.LEFT)

            bar_frame = tk.Frame(row, bg=row_bg)
            bar_frame.pack(side=tk.RIGHT)

            tk.Label(
                bar_frame,
                text=f"{day.temp_min:.0f}{temp_unit}",
                font=("Segoe UI", 10),
                fg=TEXT_SECONDARY,
                bg=row_bg,
                width=5,
                anchor=tk.E,
            ).pack(side=tk.LEFT, padx=(0, 8))

            bar = tk.Canvas(bar_frame, width=110, height=8, bg=row_bg, highlightthickness=0)
            bar.pack(side=tk.LEFT)
            bar.create_rectangle(0, 2, 110, 6, fill=BG_INPUT, outline="")
            x1 = ((day.temp_min - global_min) / temp_span) * 110
            x2 = max(x1 + 8, ((day.temp_max - global_min) / temp_span) * 110)
            bar.create_rectangle(x1, 1, min(110, x2), 7, fill=ACCENT, outline="")

            tk.Label(
                bar_frame,
                text=f"{day.temp_max:.0f}{temp_unit}",
                font=("Segoe UI", 10, "bold"),
                fg=TEXT_PRIMARY,
                bg=row_bg,
                width=5,
                anchor=tk.E,
            ).pack(side=tk.LEFT, padx=(8, 0))

            self._bind_click_recursive(row, lambda i=idx: self._select_day(i))

    def _bind_click_recursive(self, widget: tk.Widget, callback: Callable[[], None]) -> None:
        widget.bind("<Button-1>", lambda _e: callback())
        for child in widget.winfo_children():
            self._bind_click_recursive(child, callback)

    def _select_day(self, day_index: Optional[int]) -> None:
        if self.current_report is None:
            return
        if self.selected_day_index == day_index:
            self.selected_day_index = None
        else:
            self.selected_day_index = day_index
        self.render_weather_report(self.current_report)


def run_app() -> None:
    """Launch the SkyCast Weather Forecasting GUI."""
    app = WeatherApp()
    app.mainloop()

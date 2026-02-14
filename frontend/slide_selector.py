"""
Slide selector GUI – lets the user mark slides for exclusion before processing.
"""

from typing import List, Set, Optional
import customtkinter as ctk
from PIL import Image

from frontend.theme import (
    ACCENT,
    ACCENT_HOVER,
    BG,
    FG,
    MUTED,
    BORDER,
    CARD_BG,
    INPUT_BG,
    INPUT_HOVER,
    RED,
    RED_HOVER,
    RED_BG,
    RED_BG_HOVER,
    GREEN,
    GREEN_HOVER,
    GREEN_BG,
)
from frontend.utils import force_focus


# ---------------------------------------------------------------------------
# Slide selector
# ---------------------------------------------------------------------------


class SlideSelectorApp:
    """GUI that lets the user mark slides for exclusion before processing.

    Controls:
    - Left/Right arrows: Navigate slides
    - Enter/Space: Toggle exclude for current slide
    - Escape: Abort (returns None)
    - Q: Confirm and continue
    """

    def __init__(self, image_paths: List[str]) -> None:
        self._image_paths = image_paths
        self._excluded: Set[int] = set()
        self._current_index: int = 0
        self._aborted: bool = False
        self._current_image = None  # prevent garbage collection of CTkImage
        self._resize_job = None

        ctk.set_appearance_mode("light")
        ctk.set_default_color_theme("blue")

        self.root = ctk.CTk()
        self.root.title("Slide Selector")
        self.root.configure(fg_color=BG)
        self.root.resizable(True, True)

        self._build_ui()
        self._center_window()

        self.root.update()  # Force full update so widgets are sized
        self._update_display()

        # Focus
        self.root.lift()
        self.root.attributes("-topmost", True)
        self.root.update()
        force_focus(self.root)
        self.root.after(200, lambda: self.root.attributes("-topmost", False))
        self.root.focus_force()

        # Close = abort
        self.root.protocol("WM_DELETE_WINDOW", self._on_abort)

    # ------------------------------------------------------------------ UI --

    def _build_ui(self) -> None:
        # Container
        container = ctk.CTkFrame(self.root, fg_color=BG)
        container.pack(fill="both", expand=True, padx=24, pady=16)

        # Top row: title + status
        top_frame = ctk.CTkFrame(container, fg_color=BG)
        top_frame.pack(fill="x", pady=(0, 8))

        ctk.CTkLabel(
            top_frame,
            text="Slide Selector",
            font=ctk.CTkFont(size=22, weight="bold"),
            text_color=FG,
        ).pack(side="left")

        self._status_label = ctk.CTkLabel(
            top_frame,
            text="",
            font=ctk.CTkFont(size=13),
            text_color=MUTED,
        )
        self._status_label.pack(side="right")

        # Slide counter
        self._counter_label = ctk.CTkLabel(
            container,
            text="",
            font=ctk.CTkFont(size=14, weight="bold"),
            text_color=FG,
        )
        self._counter_label.pack(pady=(0, 8))

        # Image frame with border
        self._image_frame = ctk.CTkFrame(
            container,
            fg_color=CARD_BG,
            border_color=BORDER,
            border_width=2,
            corner_radius=12,
        )
        self._image_frame.pack(fill="both", expand=True, pady=(0, 12))

        self._image_label = ctk.CTkLabel(self._image_frame, text="")
        self._image_label.pack(expand=True, padx=8, pady=8)

        # Exclude badge
        self._badge_label = ctk.CTkLabel(
            container,
            text="",
            font=ctk.CTkFont(size=13, weight="bold"),
            height=28,
            corner_radius=6,
        )
        self._badge_label.pack(pady=(0, 8))

        # Navigation + toggle row
        nav_frame = ctk.CTkFrame(container, fg_color=BG)
        nav_frame.pack(fill="x", pady=(0, 8))

        self._prev_btn = ctk.CTkButton(
            nav_frame,
            text="←  Previous",
            width=120,
            height=38,
            font=ctk.CTkFont(size=13),
            fg_color=INPUT_BG,
            hover_color=INPUT_HOVER,
            text_color=FG,
            corner_radius=8,
            command=self._go_prev,
        )
        self._prev_btn.pack(side="left")

        self._next_btn = ctk.CTkButton(
            nav_frame,
            text="Next  →",
            width=120,
            height=38,
            font=ctk.CTkFont(size=13),
            fg_color=INPUT_BG,
            hover_color=INPUT_HOVER,
            text_color=FG,
            corner_radius=8,
            command=self._go_next,
        )
        self._next_btn.pack(side="right")

        self._toggle_btn = ctk.CTkButton(
            nav_frame,
            text="",
            width=200,
            height=38,
            font=ctk.CTkFont(size=13, weight="bold"),
            corner_radius=8,
            command=self._toggle,
        )
        self._toggle_btn.pack(expand=True, padx=16)

        # Bottom row: instructions + action buttons
        bottom_frame = ctk.CTkFrame(container, fg_color=BG)
        bottom_frame.pack(fill="x")

        ctk.CTkLabel(
            bottom_frame,
            text="← → Navigate   |   Enter/Space: Toggle   |   Q: Confirm   |   Esc: Abort",
            font=ctk.CTkFont(size=11),
            text_color=MUTED,
        ).pack(side="left")

        abort_btn = ctk.CTkButton(
            bottom_frame,
            text="Abort",
            width=80,
            height=34,
            font=ctk.CTkFont(size=13),
            fg_color=RED_BG,
            hover_color=RED_BG_HOVER,
            text_color=RED,
            border_color=RED,
            border_width=1,
            corner_radius=8,
            command=self._on_abort,
        )
        abort_btn.pack(side="right", padx=(8, 0))

        confirm_btn = ctk.CTkButton(
            bottom_frame,
            text="Confirm",
            width=100,
            height=34,
            font=ctk.CTkFont(size=13, weight="bold"),
            fg_color=ACCENT,
            hover_color=ACCENT_HOVER,
            text_color=BG,
            corner_radius=8,
            command=self._on_confirm,
        )
        confirm_btn.pack(side="right")

        # Key bindings
        self.root.bind("<Key>", self._on_key)
        self.root.bind("<Configure>", self._on_resize)

    # ----------------------------------------------- Display / navigation --

    def _update_display(self) -> None:
        if not self.root.winfo_exists():
            return

        idx = self._current_index
        page_num = idx + 1
        total = len(self._image_paths)
        is_excluded = page_num in self._excluded

        try:
            scaling = self.root._get_window_scaling()
        except AttributeError:
            scaling = 1.0

        # Determine available area for image (logical pixels)
        # winfo_width/height return physical pixels on HighDPI Windows
        frame_w = self._image_frame.winfo_width() / scaling
        frame_h = self._image_frame.winfo_height() / scaling

        if frame_w > 100 and frame_h > 100:
             max_w = frame_w - 32  # Padding
             max_h = frame_h - 32
        else:
             # Fallback
             win_w = self.root.winfo_width() / scaling
             win_h = self.root.winfo_height() / scaling
             if win_w < 200: win_w = 700
             if win_h < 200: win_h = 750
             max_w = max(win_w - 80, 400)
             max_h = max(win_h - 260, 300)

        img = Image.open(self._image_paths[idx])
        # Calculate resize ratio
        ratio = min(max_w / img.width, max_h / img.height, 1.0)
        new_size = (int(img.width * ratio), int(img.height * ratio))

        ctk_img = ctk.CTkImage(light_image=img, dark_image=img, size=new_size)
        self._image_label.configure(image=ctk_img, text="")
        self._current_image = ctk_img

        self._counter_label.configure(text=f"Slide {page_num} of {total}")
        self._status_label.configure(
            text=f"{len(self._excluded)} slide{'s' if len(self._excluded) != 1 else ''} excluded"
        )

        if is_excluded:
            self._badge_label.configure(text="  EXCLUDED  ", fg_color=RED_BG, text_color=RED)
            self._image_frame.configure(border_color=RED)
        else:
            self._badge_label.configure(text="  INCLUDED  ", fg_color=GREEN_BG, text_color=GREEN)
            self._image_frame.configure(border_color=BORDER)

        if is_excluded:
            self._toggle_btn.configure(
                text="Include this slide", fg_color=GREEN, hover_color=GREEN_HOVER, text_color=BG
            )
        else:
            self._toggle_btn.configure(
                text="Exclude this slide", fg_color=RED, hover_color=RED_HOVER, text_color=BG
            )

        self._prev_btn.configure(state="normal" if idx > 0 else "disabled")
        self._next_btn.configure(state="normal" if idx < total - 1 else "disabled")

    def _go_prev(self) -> None:
        if self._current_index > 0:
            self._current_index -= 1
            self._update_display()

    def _go_next(self) -> None:
        if self._current_index < len(self._image_paths) - 1:
            self._current_index += 1
            self._update_display()

    def _toggle(self) -> None:
        page_num = self._current_index + 1
        if page_num in self._excluded:
            self._excluded.remove(page_num)
        else:
            self._excluded.add(page_num)
        self._update_display()

    # ------------------------------------------------- Event handlers --

    def _on_key(self, event) -> None:
        if event.keysym in ("Right", "Down"):
            self._go_next()
        elif event.keysym in ("Left", "Up"):
            self._go_prev()
        elif event.keysym in ("Return", "space"):
            self._toggle()
        elif event.keysym in ("q", "Q"):
            self._on_confirm()
        elif event.keysym == "Escape":
            self._on_abort()

    def _on_resize(self, event) -> None:
        if self._resize_job is not None:
            self.root.after_cancel(self._resize_job)
        self._resize_job = self.root.after(150, self._update_display)

    # ----------------------------------------------------------- Actions --

    def _on_confirm(self) -> None:
        self._safe_close()

    def _on_abort(self) -> None:
        self._aborted = True
        self._safe_close()

    def _safe_close(self) -> None:
        """Hide window and exit mainloop; cleanup happens after mainloop returns."""
        try:
            self.root.withdraw()
        except Exception:
            pass
        self.root.quit()

    # ----------------------------------------------------------- Helpers --

    def _center_window(self) -> None:
        self.root.update_idletasks()
        w = max(self.root.winfo_width(), 700)
        h = max(self.root.winfo_height(), 750)
        x = (self.root.winfo_screenwidth() - w) // 2
        y = (self.root.winfo_screenheight() - h) // 2
        self.root.geometry(f"{w}x{h}+{x}+{y}")

    def run(self) -> Optional[Set[int]]:
        """Run the mainloop and return the set of excluded slide numbers, or None if aborted."""
        self.root.mainloop()
        # Cancel all pending 'after' callbacks, then destroy.
        try:
            for after_id in self.root.tk.eval('after info').split():
                try:
                    self.root.tk.call('after', 'cancel', after_id)
                except Exception:
                    pass
        except Exception:
            pass
        try:
            self.root.destroy()
        except Exception:
            pass

        if self._aborted:
            return None
        return self._excluded


# ---------------------------------------------------------------------------
# Public entry point
# ---------------------------------------------------------------------------


def select_slides_to_exclude(image_paths: List[str]) -> Optional[Set[int]]:
    """
    Open the slide selector GUI.

    Returns:
        Set of 1-based page numbers to exclude, or None if aborted.
    """
    if not image_paths:
        return set()
    app = SlideSelectorApp(image_paths)
    return app.run()

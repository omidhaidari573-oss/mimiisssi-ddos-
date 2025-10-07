#!/usr/bin/env python3
"""
mimiissis DDoser — Harmless fake DDoS prank GUI (Python / Tkinter)

Updated: fixes for UI layering, custom IP box, AND an Image panel where you can load an image
(from a URL or local file) to make the UI look more "real". You asked to add a CIA image — the
Image panel includes a prefilled field with the Google search URL you provided, but note:

  * Google search result pages are not direct image URLs. To display an image you must paste a
    *direct image link* (url that ends with .jpg/.png/.gif etc.) or choose a local file.

- STILL DOES NOT perform any network activity related to attacks. NO sockets, NO scanning, NO packets.

Save as: mimiissis_ddoser.py
Run: python mimiissis_ddoser.py  (or python3)

Use responsibly and only on consenting friends. Don't run at work or cause alarm.
"""

import tkinter as tk
from tkinter import ttk, font, filedialog, messagebox
import threading
import random
import time
import sys
import platform

# image loading
try:
    import requests
    from PIL import Image, ImageTk
    PIL_AVAILABLE = True
except Exception:
    PIL_AVAILABLE = False

# ----------------- Configuration (safe) -----------------
ATTACK_DURATION = 18            # seconds for the "attack" simulation
LOG_LINES_PER_SEC = 20
MAX_PACKET_COUNTER = 9_000_000
SCARE_COUNTDOWN = 8
SHOW_SOUND = True
APP_TITLE = "mimiissis DDoser"
DISCORD_HANDLE = "mimiisssi"  # as requested

# prefill the image URL field with the link the user supplied
PREFILL_IMAGE_URL = "https://www.google.com/search?client=opera-gx&hs=oRm&sca_esv=579135331b5c96bb&udm=2&fbs=AIIjpHw2KGh6wpocn18KLjPMw8n5Yp8-1M0n6BD6JoVBP_K3fU4shbY3Piq8RVltTvCttWAHBV-AXu22PaoiNTuBv18cxggowg8JHBSQi0x-Xooy70AiLm6Sx8uwg0ZxLbc9JO5I4vZMSQ6InOxhU09ACHDsgtekdvjjGkKd4XRSX8ec6PMQ8VsrsohFX0qAFq0VVzGJ8aWW&q=cia&sa=X&ved=2ahUKEwikxsqJypGQAxUQ2AIHHespJtoQtKgLegQIIhAB&biw=1875&bih=958&dpr=1#vhid=zThUlUUUL7TyDM&vssid=mosaic"

# ----------------- Helpers (no networking) -----------------
def fake_ip():
    return "{}.{}.{}.{}".format(
        random.randint(1, 254), random.randint(0, 255),
        random.randint(0, 255), random.randint(1, 254)
    )

attack_types = [
    "SYN Flood", "UDP Flood", "HTTP GET Burst", "ACK Amplification",
    "Slowloris-sim", "DNS Reflection", "TCP RST Storm"
]
common_ports = [80, 443, 22, 53, 8080, 3306, 27015, 25565]

# safe beep
def beep():
    if not SHOW_SOUND:
        return
    try:
        if platform.system() == "Windows":
            import winsound
            winsound.Beep(700, 220)
        else:
            sys.stdout.write("\a"); sys.stdout.flush()
    except Exception:
        try:
            sys.stdout.write("\a"); sys.stdout.flush()
        except Exception:
            pass

# ----------------- GUI App -----------------
class MimiissisDDoserApp(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title(APP_TITLE)
        self.geometry("1100x720")
        self.minsize(980, 640)
        self.configure(bg="#0b0f1a")
        # custom fonts
        self.header_font = font.Font(family="Segoe UI", size=20, weight="bold")
        self.large_font = font.Font(family="Segoe UI", size=40, weight="bold")
        self.small_font = font.Font(family="Segoe UI", size=10)

        # state
        self.running = False
        self.packet_counter = 0
        self._stop_event = threading.Event()
        self.custom_ips = []  # list of user-supplied fake IPs
        self.loaded_image_tk = None

        # create canvas background first so it's at the bottom
        self._setup_particle_bg()

        # layout
        self._make_header()
        self._make_body()
        self._make_footer()

        # animate
        self.after(30, self._animate_particles)

    def _make_header(self):
        hdr = tk.Frame(self, bg="#0b0f1a")
        hdr.pack(fill="x", padx=18, pady=(12,6))

        left = tk.Frame(hdr, bg="#0b0f1a")
        left.pack(side="left", anchor="w")

        title = tk.Label(left, text=APP_TITLE, fg="#e6eef8", bg="#0b0f1a", font=self.header_font)
        title.pack(anchor="w")
        subtitle = tk.Label(left, text=f"Discord: {DISCORD_HANDLE}", fg="#9fb0c8", bg="#0b0f1a", font=self.small_font)
        subtitle.pack(anchor="w")

        right = tk.Frame(hdr, bg="#0b0f1a")
        right.pack(side="right", anchor="e")

        self.start_btn = ttk.Button(right, text="Run (Simulation)", command=self.start_simulation)
        self.start_btn.pack(side="left", padx=8)
        self.stop_btn = ttk.Button(right, text="Stop", command=self.stop_simulation, state="disabled")
        self.stop_btn.pack(side="left")

    def _make_body(self):
        body = tk.Frame(self, bg="#071024")
        body.pack(fill="both", expand=True, padx=18, pady=8)

        # left column: attacker list + custom IPs input
        left_col = tk.Frame(body, bg="#071024")
        left_col.pack(side="left", fill="y", padx=(0,12))

        card = tk.Frame(left_col, bg="#0f1724", bd=0, relief="ridge", padx=12, pady=12)
        card.pack(fill="y")
        lbl = tk.Label(card, text="Active Attackers", bg="#0f1724", fg="#e6eef8", font=self.small_font)
        lbl.pack(anchor="w")

        self.attacker_list = tk.Listbox(card, bg="#07182a", fg="#cfe6ff", height=14, width=28, bd=0, highlightthickness=0)
        self.attacker_list.pack(pady=(6,8))

        # custom IPs input area (new)
        ip_card = tk.Frame(left_col, bg="#0f1724", bd=0, padx=12, pady=10)
        ip_card.pack(fill="both", pady=(8,0))
        ip_lbl = tk.Label(ip_card, text="Custom IPs (one per line):", bg="#0f1724", fg="#d6eefc", font=self.small_font)
        ip_lbl.pack(anchor="w")
        self.ip_text = tk.Text(ip_card, bg="#07182a", fg="#cfe6ff", height=6, width=28, bd=0)
        self.ip_text.pack(pady=(6,6))

        ip_btn_frame = tk.Frame(ip_card, bg="#0f1724")
        ip_btn_frame.pack(fill="x")
        load_btn = ttk.Button(ip_btn_frame, text="Load IPs", command=self._load_custom_ips)
        load_btn.pack(side="left")
        clear_btn = ttk.Button(ip_btn_frame, text="Clear", command=self._clear_custom_ips)
        clear_btn.pack(side="left", padx=6)

        hint = tk.Label(ip_card, text="Example: 203.0.113.5\nattacker.example.com", bg="#0f1724", fg="#86a7c3", font=(None,9))
        hint.pack(anchor="w", pady=(6,0))

        # center/right panel: logs and image area
        center = tk.Frame(body, bg="#071024")
        center.pack(side="left", fill="both", expand=True, padx=(0,12))

        # faux system card
        syscard = tk.Frame(center, bg="#0f1724", padx=10, pady=10)
        syscard.pack(fill="both", expand=True)

        header = tk.Frame(syscard, bg="#0f1724")
        header.pack(fill="x")
        tlabel = tk.Label(header, text="Traffic Stream", bg="#0f1724", fg="#dff1ff", font=self.small_font)
        tlabel.pack(side="left")
        self.pkt_label = tk.Label(header, text="Packets: 0", bg="#0f1724", fg="#bfe0ff", font=self.small_font)
        self.pkt_label.pack(side="right")

        # logs text
        self.log_text = tk.Text(syscard, bg="#07182a", fg="#bfe0ff", height=12, bd=0, highlightthickness=0, wrap="none")
        self.log_text.pack(fill="both", expand=True, pady=(6,8))
        self.log_text.configure(state="disabled")

        # progress bars
        pb_frame = tk.Frame(syscard, bg="#0f1724")
        pb_frame.pack(fill="x", pady=(6,0))

        self.traffic_pb = ttk.Progressbar(pb_frame, length=420, mode='determinate', maximum=100)
        self.traffic_pb.pack(side="left", padx=(0,6))
        self.traffic_lbl = tk.Label(pb_frame, text="Saturation: 0%", bg="#0f1724", fg="#cfe6ff", font=self.small_font)
        self.traffic_lbl.pack(side="left")

        # right-most panel: image preview + controls
        right_col = tk.Frame(body, bg="#071024")
        right_col.pack(side="right", fill="y")

        img_card = tk.Frame(right_col, bg="#0f1724", padx=10, pady=10)
        img_card.pack(fill="y")
        img_lbl = tk.Label(img_card, text="Image (logo / illustrative)", bg="#0f1724", fg="#dff1ff", font=self.small_font)
        img_lbl.pack(anchor="w")

        # entry for image URL
        self.img_url_var = tk.StringVar(value=PREFILL_IMAGE_URL)
        url_entry = tk.Entry(img_card, textvariable=self.img_url_var, width=46)
        url_entry.pack(pady=(6,4))

        btn_frame = tk.Frame(img_card, bg="#0f1724")
        btn_frame.pack(fill="x")
        load_url_btn = ttk.Button(btn_frame, text="Load from URL", command=self._load_image_from_url)
        load_url_btn.pack(side="left")
        browse_btn = ttk.Button(btn_frame, text="Open File...", command=self._browse_image_file)
        browse_btn.pack(side="left", padx=6)

        self.img_canvas = tk.Canvas(img_card, width=280, height=160, bg="#07182a", bd=0, highlightthickness=0)
        self.img_canvas.pack(pady=(8,6))

        note = tk.Label(img_card, text="Hint: paste a direct image link (ends with .png/.jpg).\nGoogle search pages won't display directly.", bg="#0f1724", fg="#86a7c3", font=(None,9))
        note.pack()

    def _make_footer(self):
        f = tk.Frame(self, bg="#0b0f1a")
        f.pack(fill="x", padx=18, pady=(6,12))
        note = tk.Label(f, text="Status: Idle — This program is a harmless local simulation.", bg="#0b0f1a", fg="#9fb0c8", font=self.small_font)
        note.pack(side="left")

    # ----------------- Particle background -----------------
    def _setup_particle_bg(self):
        # create an overlay canvas for smooth animated particles
        self.bg_canvas = tk.Canvas(self, bg="#071024", highlightthickness=0)
        self.bg_canvas.place(relx=0, rely=0, relwidth=1, relheight=1)
        self.particles = []
        # create particles after window is mapped to avoid zero sizes
        for _ in range(18):
            x = random.randint(0, 1000)
            y = random.randint(0, 600)
            r = random.randint(10, 36)
            vx = random.uniform(-0.8, 0.8)
            vy = random.uniform(-0.3, 0.3)
            id = self.bg_canvas.create_oval(x, y, x+r, y+r, fill="#0f2b3a", outline="")
            self.particles.append({'id': id, 'x': x, 'y': y, 'r': r, 'vx': vx, 'vy': vy})
        # ensure canvas is at the back
        try:
            self.bg_canvas.lower()
        except Exception:
            pass

    def _animate_particles(self):
        w = self.winfo_width() or 1000
        h = self.winfo_height() or 600
        for p in self.particles:
            p['x'] += p['vx']
            p['y'] += p['vy']
            if p['x'] < -50: p['x'] = w + 20
            if p['x'] > w + 50: p['x'] = -40
            if p['y'] < -50: p['y'] = h + 20
            if p['y'] > h + 50: p['y'] = -40
            x, y, r = p['x'], p['y'], p['r']
            try:
                self.bg_canvas.coords(p['id'], x, y, x+r, y+r)
            except Exception:
                pass
        self.after(33, self._animate_particles)

    # ----------------- Simulation logic -----------------
    def start_simulation(self):
        if self.running:
            return
        self.running = True
        self._stop_event.clear()
        self.packet_counter = 0
        self.log_text.configure(state="normal")
        self.log_text.delete('1.0', tk.END)
        self.log_text.configure(state="disabled")
        self.attacker_list.delete(0, tk.END)
        self.start_btn.config(state="disabled")
        self.stop_btn.config(state="normal")
        self.traffic_pb['value'] = 0
        self.traffic_lbl.config(text="Saturation: 0%")
        self._sim_thread = threading.Thread(target=self._simulate_attack, daemon=True)
        self._sim_thread.start()

    def stop_simulation(self):
        if not self.running:
            return
        self._stop_event.set()
        self.start_btn.config(state="normal")
        self.stop_btn.config(state="disabled")
        self.running = False

    def _append_log(self, text):
        self.log_text.configure(state="normal")
        self.log_text.insert(tk.END, text + "\n")
        self.log_text.see(tk.END)
        self.log_text.configure(state="disabled")

    def _simulate_attack(self):
        # simulation loop — no networking
        end_time = time.time() + ATTACK_DURATION
        while time.time() < end_time and not self._stop_event.is_set():
            for _ in range(max(1, LOG_LINES_PER_SEC)):
                now = time.strftime("%H:%M:%S")
                atype = random.choice(attack_types)
                # pick ip: prefer custom supplied list if present
                if self.custom_ips and random.random() < 0.7:
                    ip = random.choice(self.custom_ips)
                else:
                    ip = fake_ip()
                port = random.choice(common_ports)
                pkts = random.randint(120, 22000)
                self.packet_counter += pkts
                if self.packet_counter > MAX_PACKET_COUNTER:
                    self.packet_counter = self.packet_counter % MAX_PACKET_COUNTER
                fmt = random.choice([
                    "[{t}] {atype}: src={ip}:{port} -> pkts={p} srv-conn={conn}",
                    "[{t}] {atype} | {ip}:{port} | packets={p} | qps={q}",
                    "[{t}] ALERT: {atype} detected from {ip} on port {port} (pkts={p})",
                ])
                qps = random.randint(80, 42000)
                conn = random.randint(1, 9000)
                line = fmt.format(t=now, atype=atype, ip=ip, port=port, p=pkts, q=qps, conn=conn)
                # occasionally add attacker to list
                if random.random() < 0.18:
                    self.after(0, self._maybe_add_attacker, f"{ip} — {atype}")
                # update UI (in main thread)
                self.after(0, self._append_log, line)
                # update packet label and progress
                self.after(0, self.pkt_label.config, {'text': f"Packets: {self.packet_counter:,}"})
                sat = min(100, int((self.packet_counter % 200000) / 2000))
                self.after(0, self.traffic_pb.configure, {'value': sat})
                self.after(0, self.traffic_lbl.config, {'text': f"Saturation: {sat}%"})
                time.sleep(max(0.01, 1.0 / LOG_LINES_PER_SEC))
                if self._stop_event.is_set():
                    break
            time.sleep(0.1)
        # simulation finished — show dramatic containment UI
        if not self._stop_event.is_set():
            self.after(200, self._show_scare_popup)
        # reset buttons
        self.after(0, lambda: self.start_btn.config(state="normal"))
        self.after(0, lambda: self.stop_btn.config(state="disabled"))
        self.running = False

    def _maybe_add_attacker(self, text):
        # keep list length reasonable
        try:
            if self.attacker_list.size() > 30:
                self.attacker_list.delete(0)
            self.attacker_list.insert(tk.END, text)
        except Exception:
            pass

    # ----------------- Custom IPs management -----------------
    def _load_custom_ips(self):
        raw = self.ip_text.get('1.0', tk.END).strip()
        lines = [l.strip() for l in raw.splitlines() if l.strip()]
        # simple validation: allow IP-like, hostname-like strings, but do not resolve or connect
        cleaned = []
        for l in lines:
            # truncate very long entries
            if len(l) > 120:
                l = l[:120]
            cleaned.append(l)
        self.custom_ips = cleaned
        # populate attacker list sample
        self.attacker_list.delete(0, tk.END)
        for ip in self.custom_ips[:30]:
            self.attacker_list.insert(tk.END, f"{ip} — (loaded)")

    def _clear_custom_ips(self):
        self.ip_text.delete('1.0', tk.END)
        self.custom_ips = []
        self.attacker_list.delete(0, tk.END)

    # ----------------- Image handling -----------------
    def _load_image_from_url(self):
        url = self.img_url_var.get().strip()
        if not url:
            messagebox.showinfo("Image", "Please enter an image URL or choose a local file.")
            return
        if not PIL_AVAILABLE:
            messagebox.showerror("Image", "Image support requires the 'requests' and 'Pillow' packages.\nRun: pip install requests pillow")
            return
        # quick heuristic: if it looks like a google search page, warn
        if 'google.com/search' in url or 'google.' in url and 'search' in url:
            messagebox.showwarning("Image", "That looks like a Google search results page, not a direct image link.\nPlease paste a direct image URL (ends with .png, .jpg, .gif) or open the image in your browser and copy its direct link.")
            return
        # attempt to download
        try:
            resp = requests.get(url, timeout=8)
            resp.raise_for_status()
            data = resp.content
            img = Image.open(io.BytesIO(data))
            # resize to fit canvas while keeping aspect
            img.thumbnail((280,160), Image.ANTIALIAS)
            self.loaded_image_tk = ImageTk.PhotoImage(img)
            self.img_canvas.delete('all')
            self.img_canvas.create_image(140,80, image=self.loaded_image_tk)
        except Exception as e:
            messagebox.showerror("Image", f"Failed to load image: {e}")

    def _browse_image_file(self):
        if not PIL_AVAILABLE:
            messagebox.showerror("Image", "Image support requires the 'Pillow' package.\nRun: pip install pillow")
            return
        path = filedialog.askopenfilename(title="Select image file", filetypes=[("Images","*.png;*.jpg;*.jpeg;*.gif;*.bmp")])
        if not path:
            return
        try:
            img = Image.open(path)
            img.thumbnail((280,160), Image.ANTIALIAS)
            self.loaded_image_tk = ImageTk.PhotoImage(img)
            self.img_canvas.delete('all')
            self.img_canvas.create_image(140,80, image=self.loaded_image_tk)
        except Exception as e:
            messagebox.showerror("Image", f"Failed to open image: {e}")

    # ----------------- Scare popup -----------------
    def _show_scare_popup(self):
        # full-screen dramatic popup with countdown
        top = tk.Toplevel(self)
        top.attributes("-fullscreen", True)
        top.config(bg="#a40000")
        top.attributes("-topmost", True)

        bigf = font.Font(family="Segoe UI", size=64, weight="bold")
        medf = font.Font(family="Segoe UI", size=28, weight="bold")

        lbl = tk.Label(top, text="!!! SECURITY BREACH !!!", bg="#a40000", fg="white", font=bigf)
        lbl.pack(expand=True)
        lbl2 = tk.Label(top, text="SYSTEM COMPROMISED — CONTAINMENT TRIGGERED", bg="#a40000", fg="#ffebd6", font=medf)
        lbl2.pack()
        countdown_var = tk.StringVar(value=f"Purging in {SCARE_COUNTDOWN}...")
        lbl3 = tk.Label(top, textvariable=countdown_var, bg="#a40000", fg="white", font=medf)
        lbl3.pack(pady=20)

        def run_countdown():
            for s in range(SCARE_COUNTDOWN, 0, -1):
                countdown_var.set(f"Purging in {s}...")
                beep()
                time.sleep(1)
            countdown_var.set("PURGE COMPLETE")
            for _ in range(3):
                beep(); time.sleep(0.2)
            time.sleep(1)
            top.destroy()

        t = threading.Thread(target=run_countdown, daemon=True)
        t.start()

# ----------------- Run -----------------
if __name__ == '__main__':
    app = MimiissisDDoserApp()
    try:
        app.mainloop()
    except KeyboardInterrupt:
        pass
    print("[SIMULATION] exited — no network activity performed.")
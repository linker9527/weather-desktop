# -*- coding: utf-8 -*-
"""weather-desktop: 右下角单行天气条（免安装，启动即有）。

数据源：wttr.is 主 / wttr.in 备（同后端等价，仅失败切换）。
语言：zh（默认，中文界面 + 按 IP 定位） / en（英文界面 + 国外位置）。
用法：
  双击 start.py 或运行 pythonw.exe weather_bar.py
  右键菜单：刷新 / 切换城市 / 切换单位 / 切换语言 / 设置自动启动 / 退出
"""
import ctypes
import json
import math
import os
import threading
import time
import tkinter as tk
import tkinter.font as tkfont
import urllib.parse
import urllib.request
from datetime import datetime

HERE = os.path.dirname(os.path.abspath(__file__))
DATA_FILE = os.path.join(HERE, "config.json")
CACHE_FILE = os.path.join(HERE, "cache.json")
DOMAINS = ("wttr.is", "wttr.in")
REFRESH_MS = 10 * 60 * 1000  # 10 分钟
TIMEOUT = 8
LONG_PRESS_MS = 400  # 长按超过此毫秒数进入拖动
DRAG_THRESHOLD = 4   # 移动超过此像素视为拖动而非点击
AUTO_SCROLL_MS = 20000  # 每一行停留时间（20 秒）
AUTO_SCROLL_PAUSE_MS = 6000  # 手动滚动后暂停自动滚动

# en 模式默认国外位置（未手动指定城市时使用）
DEFAULT_EN_LOCATION = "New York"

# weatherCode -> (图标, 中文简短描述, 英文简短描述)
WMO = {
    113: ("☀", "晴", "Sunny"), 116: ("⛅", "多云", "Partly cloudy"),
    119: ("☁", "阴", "Cloudy"), 122: ("☁", "阴", "Overcast"),
    143: ("≡", "雾", "Mist"), 148: ("≡", "雾", "Mist"),
    149: ("≡", "雾", "Mist"), 150: ("≡", "雾", "Haze"),
    152: ("🌫", "雾霾", "Smog"), 153: ("≡", "雾", "Mist"),
    154: ("≡", "雾", "Mist"), 176: ("🌦", "阵雨", "Showers"),
    179: ("🌨", "阵雪", "Snow showers"), 182: ("🌧", "冻雨", "Freezing rain"),
    185: ("🌧", "冻雨", "Freezing rain"), 200: ("⛈", "雷阵雨", "Thunderstorm"),
    227: ("🌨", "吹雪", "Blowing snow"), 230: ("❄", "暴雪", "Blizzard"),
    248: ("≡", "雾", "Fog"), 260: ("≡", "冻雾", "Freezing fog"),
    263: ("🌧", "毛毛雨", "Drizzle"), 266: ("🌧", "毛毛雨", "Drizzle"),
    281: ("🌧", "冻雨", "Freezing drizzle"), 284: ("🌧", "冻雨", "Freezing drizzle"),
    293: ("🌦", "小雨", "Light rain"), 296: ("🌧", "小雨", "Light rain"),
    299: ("🌦", "中雨", "Moderate rain"), 302: ("🌧", "中雨", "Moderate rain"),
    305: ("🌧", "大雨", "Heavy rain"), 308: ("🌧", "大雨", "Heavy rain"),
    311: ("🌧", "冻雨", "Freezing rain"), 314: ("🌧", "冻雨", "Freezing rain"),
    317: ("🌨", "小雪", "Light snow"), 320: ("🌨", "小雪", "Light snow"),
    323: ("🌨", "中雪", "Moderate snow"), 326: ("🌨", "中雪", "Moderate snow"),
    329: ("❄", "大雪", "Heavy snow"), 332: ("❄", "大雪", "Heavy snow"),
    335: ("❄", "暴雪", "Blizzard"), 338: ("❄", "暴雪", "Blizzard"),
    350: ("🌧", "冰雹", "Hail"), 353: ("🌦", "阵雨", "Showers"),
    356: ("🌧", "阵雨", "Showers"), 359: ("🌧", "大阵雨", "Heavy showers"),
    362: ("🌨", "阵雪", "Snow showers"), 365: ("🌨", "大阵雪", "Heavy snow showers"),
    368: ("🌨", "阵雪", "Snow showers"), 371: ("❄", "大阵雪", "Heavy snow showers"),
    374: ("🌧", "冰雹", "Hail"), 377: ("🌧", "冰雹", "Hail"),
    386: ("⛈", "雷阵雨", "Thunderstorm"), 389: ("⛈", "雷雨", "Thunderstorm"),
    392: ("⛈", "雷雪", "Thundersnow"), 395: ("⛈", "雷雪", "Thundersnow"),
}

DEFAULT_CONFIG = {"city": "", "unit": "C", "lang": "zh", "font_size": 10, "pos": None}

TEXT = {
    "zh": {
        "loading": "⟳ 获取天气…",
        "refreshing": "⟳ 刷新中…",
        "offline": "离线 · 无缓存",
        "cached": "(缓存)",
        "cache_src": "缓存",
        "feels": "体感%s°",
        "hum": "湿%s%%",
        "wind": "风%s%s",
        "menu_refresh": "立即刷新",
        "menu_details": "逐小时详情…",
        "menu_reset_pos": "复位到右下角",
        "menu_city": "切换城市…",
        "menu_unit": "切换 °C / °F",
        "menu_lang": "切换 中文 / English",
        "menu_autostart_on": "开机自启动",
        "menu_autostart_off": "取消开机自启动",
        "menu_exit": "退出",
        "city_title": "设置城市",
        "city_label": "城市名（留空=按IP自动定位）：",
        "city_save": "保存并刷新",
        "tip_here": "当前位置",
        "tip_feels": "体感 %s°%s · 湿度 %s%% · 风速 %s %s %s · 气压 %s hPa",
        "tip_precip": "降水 %s mm · 能见度 %s km · UV %s",
        "tip_extra": "云量 %s%% · 露点 %s°%s · 阵风 %s%s · 观测 %s",
        "tip_sun": "日出 %s · 日落 %s · %s",
        "det_title": "逐小时预报",
        "det_head": "时间   温度  降雨%  云量%  风速  阵风  露点",
    },
    "en": {
        "loading": "⟳ Loading…",
        "refreshing": "⟳ Refreshing…",
        "offline": "Offline · no cache",
        "cached": "(cached)",
        "cache_src": "cache",
        "feels": "Feels %s°",
        "hum": "Hum %s%%",
        "wind": "Wind %s%s",
        "menu_refresh": "Refresh now",
        "menu_details": "Hourly details…",
        "menu_reset_pos": "Reset position",
        "menu_city": "Change city…",
        "menu_unit": "Switch °C / °F",
        "menu_lang": "Switch 中文 / English",
        "menu_autostart_on": "Start at login",
        "menu_autostart_off": "Disable start at login",
        "menu_exit": "Exit",
        "city_title": "Set city",
        "city_label": "City (blank = auto by IP):",
        "city_save": "Save & refresh",
        "tip_here": "Current location",
        "tip_feels": "Feels %s°%s · Humidity %s%% · Wind %s %s %s · Pressure %s hPa",
        "tip_precip": "Precip %s mm · Visibility %s km · UV %s",
        "tip_extra": "Cloud %s%% · Dew %s°%s · Gust %s%s · Observed %s",
        "tip_sun": "Sunrise %s · Sunset %s · %s",
        "det_title": "Hourly forecast",
        "det_head": "Time   Temp  Rain%  Cloud%  Wind  Gust  Dew",
    },
}


def load_json(path, fallback):
    try:
        with open(path, "r", encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return fallback


def save_json(path, obj):
    try:
        with open(path, "w", encoding="utf-8") as f:
            json.dump(obj, f, ensure_ascii=False, indent=2)
    except Exception:
        pass


def location_for(city, lang):
    """en 模式下未指定城市时使用国外默认位置，避免按国内 IP 定位。"""
    c = (city or "").strip()
    if c:
        return c
    return DEFAULT_EN_LOCATION if lang == "en" else ""


def fetch_weather(city, unit, lang="zh"):
    """依次尝试 wttr.is / wttr.in，成功返回 (j1数据, 使用域名)。"""
    cache = load_json(CACHE_FILE, {})
    params = "format=j1&lang=%s" % ("en" if lang == "en" else "zh")
    params += "&m" if unit == "C" else "&u"
    loc = location_for(city, lang)
    city_q = urllib.parse.quote(loc) if loc else ""
    for domain in DOMAINS:
        url = "https://%s/%s?%s" % (domain, city_q, params)
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "weather-desktop/1.0"})
            with urllib.request.urlopen(req, timeout=TIMEOUT) as r:
                data = json.load(r)
            if data.get("current_condition"):
                return data, domain
        except Exception:
            continue
    return cache.get("data"), None


def describe(data, unit, lang="zh"):
    t = TEXT.get(lang, TEXT["zh"])
    if not data:
        return t["offline"], "#9aa0a6", ""
    c = data["current_condition"][0]
    code = int(c.get("weatherCode", 113))
    fallback_desc = c.get("weatherDesc", [{}])[0].get("value", "Weather" if lang == "en" else "天气")
    entry = WMO.get(code)
    icon = entry[0] if entry else ("☁", "☁", "☁")[0]
    desc = (entry[2] if lang == "en" else entry[1]) if entry else fallback_desc
    temp = c.get("temp_" + unit, c.get("temp_C"))
    feel = c.get("FeelsLike" + unit, c.get("FeelsLikeC"))
    humidity = c.get("humidity", "?")
    wind = c.get("windspeedKmph" if unit == "C" else "windspeedMiles", "?")
    wind_unit = "km/h" if unit == "C" else "mph"
    area = ""
    try:
        area = data["nearest_area"][0]["areaName"][0]["value"]
    except Exception:
        pass
    line = "%s %s°%s  %s  %s  %s  %s" % (
        icon, temp, unit, desc,
        t["feels"] % feel, t["hum"] % humidity, t["wind"] % (wind, wind_unit),
    )
    tip = "%s | %s\n%s\n" % (
        area or t["tip_here"], desc,
        t["tip_feels"] % (feel, unit, humidity, c.get("winddir16Point", ""),
                          wind, wind_unit, c.get("pressure", "?")),
    )
    tip += t["tip_precip"] % (c.get("precipMM", "?"), c.get("visibility", "?"), c.get("uvIndex", "?")) + "\n"
    dew_key = "DewPointC" if unit == "C" else "DewPointF"
    hour0 = data.get("weather", [{}])[0].get("hourly", [{}])[0]
    gust = hour0.get("WindGustKmph" if unit == "C" else "WindGustMiles", "?")
    tip += t["tip_extra"] % (
        c.get("cloudcover", "?"), hour0.get(dew_key, "?"), unit,
        gust, wind_unit, c.get("observation_time", "?"),
    ) + "\n"
    try:
        astro = data["weather"][0]["astronomy"][0]
        tip += t["tip_sun"] % (astro.get("sunrise", "?"), astro.get("sunset", "?"),
                              astro.get("moon_phase", "")) + "\n"
    except Exception:
        pass
    for d in data.get("weather", [])[:3]:
        t_key = "maxtemp" + unit
        l_key = "mintemp" + unit
        tip += "%s  %s~%s°%s\n" % (
            d.get("date", ""), d.get(l_key, "?"), d.get(t_key, "?"), unit
        )
    return line, "#202124", tip.rstrip()


def build_pages(data, unit="C", lang="zh"):
    """返回 (pages, auto_indices)。

    pages[0] 当前天气；之后每天一页概要 + 8 页逐小时。
    auto_indices 是自动轮播的页码（只含当前天气和每日概要，不含逐小时）。
    """
    t = TEXT.get(lang, TEXT["zh"])
    if not data:
        return [t["offline"]], [0]
    pages = [describe(data, unit, lang)[0]]  # p1: 当前天气
    auto = [0]
    temp_key = "tempC" if unit == "C" else "tempF"
    dew_key = "DewPointC" if unit == "C" else "DewPointF"
    gust_key = "WindGustKmph" if unit == "C" else "WindGustMiles"
    wind_key = "windspeedKmph" if unit == "C" else "windspeedMiles"
    w_unit = "km/h" if unit == "C" else "mph"
    for day in data.get("weather", [])[:3]:
        date = day.get("date", "")
        astro = (day.get("astronomy") or [{}])[0]
        pages.append("%s  %s~%s°%s  ☀%s~%s  ☾%s~%s  月相%s" % (
            date, day.get("mintemp" + unit, "?"), day.get("maxtemp" + unit, "?"), unit,
            astro.get("sunrise", "?"), astro.get("sunset", "?"),
            astro.get("moonrise", "?"), astro.get("moonset", "?"),
            astro.get("moon_phase", "?"),
        ))
        auto.append(len(pages) - 1)
        for h in day.get("hourly", []):
            try:
                hh = int(h.get("time", "0")) // 100
            except Exception:
                hh = 0
            pages.append("%s %02d:00  %s°%s  %s  雨%s%% 云%s%%  风%s%s 阵风%s 露点%s°" % (
                date[5:] if len(date) >= 5 else date, hh,
                h.get(temp_key, "?"), unit,
                h.get("weatherDesc", [{}])[0].get("value", ""),
                h.get("chanceofrain", "?"), h.get("cloudcover", "?"),
                h.get(wind_key, "?"), w_unit, h.get(gust_key, "?"),
                h.get(dew_key, "?"),
            ))
    return pages, auto


def hourly_text(data, unit="C", lang="zh"):
    """把 j1 的逐小时数据格式化成 3 天 × 8 条的可读文本。"""
    t = TEXT.get(lang, TEXT["zh"])
    if not data:
        return t["offline"]
    temp_key = "tempC" if unit == "C" else "tempF"
    dew_key = "DewPointC" if unit == "C" else "DewPointF"
    gust_key = "WindGustKmph" if unit == "C" else "WindGustMiles"
    wind_key = "windspeedKmph" if unit == "C" else "windspeedMiles"
    out = []
    for day in data.get("weather", [])[:3]:
        out.append("%s  %s~%s°%s" % (
            day.get("date", ""), day.get("mintemp" + unit, "?"),
            day.get("maxtemp" + unit, "?"), unit,
        ))
        out.append(t["det_head"])
        for h in day.get("hourly", []):
            try:
                hh = int(h.get("time", "0")) // 100
            except Exception:
                hh = 0
            out.append("%02d:00  %4s°  %4s%%  %5s%%  %4s  %4s  %4s" % (
                hh, h.get(temp_key, "?"), h.get("chanceofrain", "?"),
                h.get("cloudcover", "?"), h.get(wind_key, "?"),
                h.get(gust_key, "?"), h.get(dew_key, "?"),
            ))
        out.append("")
    return "\n".join(out).rstrip()


class WeatherBar:
    def __init__(self):
        self.cfg = load_json(DATA_FILE, DEFAULT_CONFIG)
        self.cfg.update({k: v for k, v in DEFAULT_CONFIG.items() if k not in self.cfg})
        if self.cfg["lang"] not in ("zh", "en"):
            self.cfg["lang"] = "zh"
        self.data = load_json(CACHE_FILE, {}).get("data")
        self.domain = "cache"
        self.busy = False
        self.drag = None
        self.pages = [TEXT[self.cfg["lang"]]["loading"]]
        self.auto_pages = [0]
        self.page_idx = 0
        self.pos = 0.0
        self.anim_after = None
        self.timer_after = None
        self.snap_after = None
        self._anim = None
        self._wheel_target = None
        self._wheel_accum = 0.0
        self._scroll_base = None
        self._fill = "#e8eaed"
        self._manual_token = None

        self.root = tk.Tk()
        self.root.withdraw()
        self.root.overrideredirect(True)
        self.root.attributes("-topmost", True)
        self.root.attributes("-alpha", 0.92)
        self.root.configure(bg="#202124")

        self.font = tkfont.Font(family="Segoe UI Emoji", size=self.cfg["font_size"])
        self.pad_x, self.pad_y = 14, 5
        self.row_h = self.font.metrics("linespace") + 2 * self.pad_y

        self.canvas = tk.Canvas(self.root, bg="#202124", highlightthickness=0, bd=0,
                                cursor="hand2")
        self.canvas.pack()
        self._upper = self.canvas.create_text(0, 0, text="", font=self.font,
                                              fill=self._fill, anchor="center")
        self._lower = self.canvas.create_text(0, 0, text="", font=self.font,
                                              fill=self._fill, anchor="center")
        self.canvas.bind("<Button-1>", self.on_press)
        self.canvas.bind("<B1-Motion>", self.on_drag)
        self.canvas.bind("<ButtonRelease-1>", self.on_release)
        self.canvas.bind("<Button-3>", self.on_menu)
        self.canvas.bind("<MouseWheel>", self.on_wheel)
        self.canvas.bind("<Button-4>", lambda e: self.on_wheel(e, -1))
        self.canvas.bind("<Button-5>", lambda e: self.on_wheel(e, 1))
        # Tk 9 起，精度触控板的滚动改为 <TouchpadScroll> 事件（不再走 <MouseWheel>）
        try:
            self.canvas.bind("<TouchpadScroll>", self.on_touchpad)
        except tk.TclError:
            pass  # Tk 8.6 没有这个事件

        self.menu = tk.Menu(self.root, tearoff=0)
        self.refresh_menu()
        self._resize()
        self.root.deiconify()
        self.refresh()
        self.root.after(REFRESH_MS, self.loop)
        self._restart_timer()

    # ---------- 页面渲染 ----------
    def _page_width(self):
        widths = [self.font.measure(p) for p in self.pages] or [100]
        return max(widths) + 2 * self.pad_x

    def _resize(self):
        w = self._page_width()
        self.canvas.configure(width=w, height=self.row_h)
        self._render()
        self.place_bottom_right()

    def _render(self):
        n = len(self.pages)
        if n == 0:
            return
        w = self.canvas.winfo_reqwidth() or self._page_width()
        h = self.row_h
        if n == 1:
            self.canvas.coords(self._upper, w / 2, h / 2)
            self.canvas.itemconfigure(self._upper, text=self.pages[0], fill=self._fill)
            self.canvas.coords(self._lower, w / 2, h * 5)
            self.canvas.itemconfigure(self._lower, text="")
            return
        fl = math.floor(self.pos)
        k = int(fl) % n
        frac = self.pos - fl
        self.canvas.coords(self._upper, w / 2, h / 2 - frac * h)
        self.canvas.itemconfigure(self._upper, text=self.pages[k], fill=self._fill)
        k2 = (k + 1) % n
        self.canvas.coords(self._lower, w / 2, h / 2 + (1 - frac) * h)
        self.canvas.itemconfigure(self._lower, text=self.pages[k2], fill=self._fill)

    def _show_status(self, text, color="#e8eaed"):
        self.pages = [text]
        self.auto_pages = [0]
        self.page_idx = 0
        self.pos = 0.0
        self._fill = color
        self._resize()

    # ---------- 平滑翻页 ----------
    def _animate_to(self, target, duration=0.30):
        n = len(self.pages)
        if n <= 1:
            return
        target = float(target)
        if abs(target - self.pos) > 1.5:
            self.pos = target
            self.page_idx = int(round(target)) % n
            self.pos = float(self.page_idx)
            self._render()
            self._restart_timer()
            return
        self._anim = {"from": self.pos, "to": target, "t0": time.monotonic(), "dur": duration}
        if self.anim_after:
            self.root.after_cancel(self.anim_after)
            self.anim_after = None
        self._anim_step()

    def _anim_step(self):
        a = self._anim
        if not a:
            return
        n = len(self.pages)
        t = (time.monotonic() - a["t0"]) / a["dur"]
        if t >= 1.0:
            self.pos = a["to"]
            self.page_idx = int(round(self.pos)) % n
            self.pos = float(self.page_idx)
            self._anim = None
            self.anim_after = None
            self._render()
            self._restart_timer()
            return
        e = 1 - (1 - t) ** 3
        self.pos = a["from"] + (a["to"] - a["from"]) * e
        self._render()
        self.anim_after = self.root.after(16, self._anim_step)

    # ---------- 定时器 ----------
    def _restart_timer(self):
        if self.timer_after:
            self.root.after_cancel(self.timer_after)
            self.timer_after = None
        self.timer_after = self.root.after(AUTO_SCROLL_MS, self._auto_tick)

    def _auto_tick(self):
        if len(self.pages) > 1:
            auto = self.auto_pages or [0]
            try:
                idx = auto.index(self.page_idx % len(self.pages))
            except ValueError:
                idx = -1
            nxt = auto[(idx + 1) % len(auto)]
            if nxt != self.page_idx:
                self._wheel_target = None
                self._animate_to(nxt)
                return
        self._restart_timer()

    # ---------- 滚轮 ----------
    def on_wheel(self, event, delta=None):
        """鼠标滚轮一格翻一页；触控板的小幅连续滚动按像素比例平滑滑动。"""
        n = len(self.pages)
        if n <= 1:
            return
        # 手动翻页时停掉自动动画
        self._anim = None
        if self.anim_after:
            self.root.after_cancel(self.anim_after)
            self.anim_after = None

        if delta is not None:
            # Button-4/5 或测试调用：直接给 ±1 页（正数=向下翻到下一页）
            page_step = 1 if delta > 0 else -1
            self.pos = float(max(0, min(n - 1, round(self.pos) + page_step)))
        else:
            raw = event.delta if hasattr(event, "delta") else 0
            if abs(raw) >= 120:
                # 传统鼠标滚轮：一格 ±120；Windows 上正数=向上滚 → 上一页
                page_step = -1 if raw > 0 else 1
                self.pos = float(max(0, min(n - 1, round(self.pos) + page_step)))
            else:
                # 触控板/精密滚轮：delta 很小，按累计比例连续滑动
                if self._scroll_base is None:
                    self._scroll_base = self.pos
                    self._wheel_accum = 0.0
                self._wheel_accum += raw
                target = self._scroll_base + self._wheel_accum / 120.0
                # 滑过整页后重置基准，继续滚动才能接着翻
                if abs(target - self._scroll_base) >= 1.0:
                    steps = int(target - self._scroll_base)
                    self._scroll_base += steps
                    self._wheel_accum -= steps * 120.0
                    target = self._scroll_base + self._wheel_accum / 120.0
                self.pos = float(max(0.0, min(n - 1.0, target)))

        self.page_idx = int(round(self.pos)) % n
        self._render()
        if self.snap_after:
            self.root.after_cancel(self.snap_after)
        self.snap_after = self.root.after(350, self._wheel_idle)

    def on_touchpad(self, event):
        """Tk 9 的 <TouchpadScroll>：event.delta 低 16 位是纵向位移，正数=向上滚。"""
        n = len(self.pages)
        if n <= 1:
            return
        raw = event.delta
        try:
            _, dy = self.root.tk.splitlist(self.root.tk.call("::tk::PreciseScrollDeltas", raw))
            dy = int(dy)
        except Exception:
            dy = raw
        if not dy:
            return
        # 手动翻页时停掉自动动画
        self._anim = None
        if self.anim_after:
            self.root.after_cancel(self.anim_after)
            self.anim_after = None
        if self._scroll_base is None:
            self._scroll_base = self.pos
            self._wheel_accum = 0.0
        # dy 正数=向上滑 → 上一页（与 Tk 自身 Text 的约定一致）
        self._wheel_accum -= dy
        target = self._scroll_base + self._wheel_accum / 120.0
        if abs(target - self._scroll_base) >= 1.0:
            steps = int(target - self._scroll_base)
            self._scroll_base += steps
            self._wheel_accum -= steps * 120.0
            target = self._scroll_base + self._wheel_accum / 120.0
        self.pos = float(max(0.0, min(n - 1.0, target)))
        self.page_idx = int(round(self.pos)) % n
        self._render()
        if self.snap_after:
            self.root.after_cancel(self.snap_after)
        self.snap_after = self.root.after(350, self._wheel_idle)

    def _wheel_idle(self):
        self.snap_after = None
        self._wheel_target = None
        self._scroll_base = None
        self._wheel_accum = 0.0
        n = len(self.pages)
        if n <= 1:
            return
        snap = float(round(self.pos))
        if abs(snap - self.pos) > 1e-6:
            self._animate_to(snap)
        else:
            self.page_idx = int(snap) % n
            self.pos = float(self.page_idx)
            self._render()
            self._restart_timer()

    # ---------- 菜单 ----------
    def refresh_menu(self):
        t = TEXT[self.cfg["lang"]]
        self.menu.delete(0, "end")
        self.menu.add_command(label=t["menu_refresh"], command=self.refresh)
        self.menu.add_command(label=t["menu_details"], command=self.show_details)
        self.menu.add_command(label=t["menu_reset_pos"], command=self.reset_position)
        self.menu.add_command(label=t["menu_city"], command=self.ask_city)
        self.menu.add_command(label=t["menu_unit"], command=self.toggle_unit)
        self.menu.add_command(label=t["menu_lang"], command=self.toggle_lang)
        self.menu.add_separator()
        self.menu.add_command(label=self.autostart_label(), command=self.toggle_autostart)
        self.menu.add_separator()
        self.menu.add_command(label=t["menu_exit"], command=self.root.destroy)

    def autostart_label(self):
        t = TEXT[self.cfg["lang"]]
        link = os.path.join(
            os.environ.get("APPDATA", ""),
            r"Microsoft\Windows\Start Menu\Programs\Startup",
            "weather-desktop.pyw"
        )
        return t["menu_autostart_off"] if os.path.exists(link) else t["menu_autostart_on"]

    # ---------- 位置 ----------
    def place_bottom_right(self):
        self.root.update_idletasks()
        w = self.canvas.winfo_reqwidth() or self._page_width()
        h = self.row_h
        sw, sh = self.root.winfo_screenwidth(), self.root.winfo_screenheight()
        pos = self.cfg.get("pos")
        if pos and len(pos) == 2:
            x, y = max(0, min(int(pos[0]), sw - w)), max(0, min(int(pos[1]), sh - h))
        else:
            x, y = sw - w - 8, sh - h - 40
        self.root.geometry("%dx%d+%d+%d" % (w, h, x, y))
        try:
            u = ctypes.windll.user32
            u.SetWindowPos.argtypes = [ctypes.c_void_p, ctypes.c_void_p,
                                       ctypes.c_int, ctypes.c_int,
                                       ctypes.c_int, ctypes.c_int, ctypes.c_uint]
            u.SetWindowPos(int(self.root.frame(), 16), -1, x, y, w, h, 0x0040)
        except Exception:
            pass

    def _move_to(self, x, y):
        self.root.geometry("+%d+%d" % (x, y))

    # ---------- 拖动 / 点击 ----------
    def on_press(self, event):
        self.drag = {
            "start_x": event.x_root, "start_y": event.y_root,
            "win_x": self.root.winfo_x(), "win_y": self.root.winfo_y(),
            "active": False, "timer": None,
        }
        self.drag["timer"] = self.root.after(
            LONG_PRESS_MS, lambda: self._activate_drag()
        )

    def _activate_drag(self):
        if self.drag is not None:
            self.drag["active"] = True
            self.canvas.configure(cursor="fleur")

    def on_drag(self, event):
        if not self.drag:
            return
        dx = event.x_root - self.drag["start_x"]
        dy = event.y_root - self.drag["start_y"]
        if not self.drag["active"]:
            if abs(dx) < DRAG_THRESHOLD and abs(dy) < DRAG_THRESHOLD:
                return
            self._activate_drag()
        if self.drag["timer"]:
            self.root.after_cancel(self.drag["timer"])
            self.drag["timer"] = None
        self._move_to(self.drag["win_x"] + dx, self.drag["win_y"] + dy)

    def on_release(self, event):
        if not self.drag:
            return
        d = self.drag
        self.drag = None
        if d["timer"]:
            self.root.after_cancel(d["timer"])
        self.canvas.configure(cursor="hand2")
        if d["active"]:
            self.cfg["pos"] = [self.root.winfo_x(), self.root.winfo_y()]
            save_json(DATA_FILE, self.cfg)
        else:
            self.refresh(manual=True)

    # ---------- 详情面板 ----------
    def show_details(self):
        t = TEXT[self.cfg["lang"]]
        win = tk.Toplevel(self.root)
        win.title(t["det_title"])
        win.attributes("-topmost", True)
        win.resizable(False, True)
        txt = tk.Text(win, width=56, height=24, bg="#202124", fg="#e8eaed",
                      font=("Consolas", 10), relief="flat", padx=10, pady=10)
        txt.insert("1.0", hourly_text(self.data, self.cfg["unit"], self.cfg["lang"]))
        txt.configure(state="disabled")
        txt.pack(fill="both", expand=True)
        win.bind("<Escape>", lambda e: win.destroy())

        state = {"dir": 1, "pause_until": 0, "after": None}

        def pause_manual(event=None):
            state["pause_until"] = time.monotonic() + AUTO_SCROLL_PAUSE_MS / 1000.0

        def tick():
            if not win.winfo_exists():
                return
            now = time.monotonic()
            if now >= state["pause_until"]:
                total = int(txt.index("end-1c").split(".")[0])
                try:
                    top = int(txt.yview()[0] * (total - 1))
                except Exception:
                    top = 0
                nxt = top + state["dir"]
                if nxt >= total:
                    nxt = max(0, total - 2)
                    state["dir"] = -1
                elif nxt < 0:
                    nxt = 0
                    state["dir"] = 1
                txt.yview_moveto(nxt / max(1.0, total - 1.0))
            state["after"] = win.after(AUTO_SCROLL_MS, tick)

        txt.bind("<MouseWheel>", pause_manual)
        txt.bind("<Button-4>", pause_manual)
        txt.bind("<Button-5>", pause_manual)
        win.bind("<Destroy>", lambda e: state["after"] and win.after_cancel(state["after"]))
        state["after"] = win.after(AUTO_SCROLL_MS, tick)

    def reset_position(self):
        self.cfg["pos"] = None
        save_json(DATA_FILE, self.cfg)
        self.place_bottom_right()

    def on_menu(self, event):
        self.refresh_menu()
        self.menu.tk_popup(event.x_root, event.y_root)

    # ---------- 数据 ----------
    def refresh(self, manual=False):
        if self.busy:
            return
        self.busy = True
        if manual:
            self._show_status(TEXT[self.cfg["lang"]]["refreshing"], "#9ecbff")
        def worker():
            city = self.cfg.get("city", "")
            unit = self.cfg.get("unit", "C")
            lang = self.cfg.get("lang", "zh")
            data, domain = fetch_weather(city, unit, lang)
            if data:
                self.data = data
                self.domain = domain or "cache"
                save_json(CACHE_FILE, {"data": data, "time": datetime.now().isoformat()})
            pages, auto = build_pages(self.data, unit, lang)
            t = TEXT[lang]
            if self.domain == "cache" and self.data:
                pages[0] += "  " + t["cached"]
            bg = "#202124"
            stamp = datetime.now().strftime("%H:%M")
            self.root.after(0, lambda: self.apply(pages, auto, bg, pages[0], domain, stamp, manual))
        threading.Thread(target=worker, daemon=True).start()

    def apply(self, pages, auto, bg, tip, domain=None, stamp="", manual=False):
        lang = self.cfg["lang"]
        t = TEXT[lang]
        self.pages = pages
        self.auto_pages = auto or [0]
        self.page_idx = 0
        self.pos = 0.0
        self._anim = None
        self._fill = "#e8eaed"
        if manual:
            src = domain if domain in ("wttr.is", "wttr.in") else t["cache_src"]
            token = object()
            self._manual_token = token
            self.pages[0] = self.pages[0] + "  ✓ %s %s" % (src, stamp)

            def restore():
                if self._manual_token is not token:
                    return
                if self.pages:
                    self.pages[0] = self.pages[0].split("  ✓ ")[0]
                self._resize()

            self.root.after(2500, restore)
        self.label = None
        self.root.configure(bg=bg)
        self.canvas.configure(bg=bg)
        self.tip = tip
        self.busy = False
        self._resize()
        self._restart_timer()

    def loop(self):
        self.refresh()
        self.root.after(REFRESH_MS, self.loop)

    def ask_city(self):
        t = TEXT[self.cfg["lang"]]
        win = tk.Toplevel(self.root)
        win.title(t["city_title"])
        win.attributes("-topmost", True)
        win.resizable(False, False)
        tk.Label(win, text=t["city_label"]).pack(padx=14, pady=(12, 4))
        var = tk.StringVar(value=self.cfg.get("city", ""))
        e = tk.Entry(win, textvariable=var, width=30)
        e.pack(padx=14, pady=4)
        e.focus_set()
        tk.Button(win, text=t["city_save"], command=lambda: (
            self.cfg.update(city=var.get().strip()),
            save_json(DATA_FILE, self.cfg),
            self.refresh(),
            win.destroy()
        )).pack(pady=(4, 12))

    def toggle_unit(self):
        self.cfg["unit"] = "F" if self.cfg["unit"] == "C" else "C"
        save_json(DATA_FILE, self.cfg)
        self.refresh()

    def toggle_lang(self):
        self.cfg["lang"] = "en" if self.cfg["lang"] == "zh" else "zh"
        self.cfg["city"] = ""
        save_json(DATA_FILE, self.cfg)
        self.refresh_menu()
        self.refresh()

    def toggle_autostart(self):
        startup = os.path.join(
            os.environ.get("APPDATA", ""),
            r"Microsoft\Windows\Start Menu\Programs\Startup"
        )
        link = os.path.join(startup, "weather-desktop.pyw")
        launcher = os.path.join(HERE, "weather_bar.py")
        if os.path.exists(link):
            os.remove(link)
        elif os.path.exists(launcher):
            with open(link, "w", encoding="utf-8") as f:
                f.write("import runpy\nrunpy.run_path(r\"%s\", run_name=\"__main__\")\n" % launcher)
        self.refresh_menu()

    def run(self):
        self.root.mainloop()


if __name__ == "__main__":
    WeatherBar().run()

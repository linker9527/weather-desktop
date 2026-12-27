# -*- coding: utf-8 -*-
"""weather-desktop: 右下角单行天气条（免安装，启动即有）。

数据源：wttr.is 主 / wttr.in 备（同后端等价，仅失败切换）。
语言：zh（默认，中文界面 + 按 IP 定位） / en（英文界面 + 国外位置）。
用法：
  双击 start.py 或启动天气条.vbs，或运行 pythonw.exe weather_bar.py
  右键菜单：刷新 / 详情 / 复位位置 / 切换城市 / 切换单位 / 切换语言 / 开机自启动 / 退出
"""
import ctypes
import json
import math
import os
import sys
import threading
import time
import tkinter as tk
import tkinter.font as tkfont
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime

HERE = os.path.dirname(os.path.abspath(__file__))
DATA_FILE = os.path.join(HERE, "config.json")
CACHE_FILE = os.path.join(HERE, "cache.json")
LOCK_FILE = os.path.join(HERE, ".weather-desktop.lock")
DOMAINS = ("wttr.is", "wttr.in")
REFRESH_MS = 20 * 60 * 1000  # 20 分钟（wttr.in 是公共服务，减少请求）
TIMEOUT = 8
LONG_PRESS_MS = 400
DRAG_THRESHOLD = 4
AUTO_SCROLL_MS = 20000       # 主条每页停留 20 秒
AUTO_SCROLL_PAUSE_MS = 6000  # 手动滚动后暂停自动滚动
WHEEL_UNIT = 120.0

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
        "city_invalid": "找不到城市「%s」，请检查拼写",
        "city_error": "查询「%s」失败：%s",
        "tip_here": "当前位置",
        "tip_feels": "体感 %s°%s · 湿度 %s%% · 风速 %s %s %s · 气压 %s hPa",
        "tip_precip": "降水 %s mm · 能见度 %s km · UV %s",
        "tip_extra": "云量 %s%% · 露点 %s°%s · 阵风 %s%s · 观测 %s",
        "tip_sun": "日出 %s · 日落 %s · %s",
        "det_title": "逐小时预报",
        "det_head": "时间   温度  降雨%  云量%  风速  阵风  露点",
        "day_moon": "月相 ",
        "moon_phases": {
            "New Moon": "新月", "Waxing Crescent": "蛾眉月", "First Quarter": "上弦月",
            "Waxing Gibbous": "盈凸月", "Full Moon": "满月", "Waning Gibbous": "亏凸月",
            "Last Quarter": "下弦月", "Waning Crescent": "残月",
        },
        "day_rain": "雨", "day_cloud": "云", "day_wind": "风",
        "day_gust": "阵风", "day_dew": "露点",
        "cache_age": "缓存于 %s",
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
        "city_invalid": "City \"%s\" not found. Check the spelling.",
        "city_error": "Failed to query \"%s\": %s",
        "tip_here": "Current location",
        "tip_feels": "Feels %s°%s · Humidity %s%% · Wind %s %s %s · Pressure %s hPa",
        "tip_precip": "Precip %s mm · Visibility %s km · UV %s",
        "tip_extra": "Cloud %s%% · Dew %s°%s · Gust %s%s · Observed %s",
        "tip_sun": "Sunrise %s · Sunset %s · %s",
        "det_title": "Hourly forecast",
        "det_head": "Time   Temp  Rain%  Cloud%  Wind  Gust  Dew",
        "day_moon": "Moon ",
        "moon_phases": {},
        "day_rain": "Rain", "day_cloud": "Cloud", "day_wind": "Wind",
        "day_gust": "Gust", "day_dew": "Dew",
        "cache_age": "cached at %s",
    },
}

BG = "#202124"
FG = "#e8eaed"


def load_json(path, fallback):
    try:
        with open(path, "r", encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return fallback


def save_json(path, obj):
    """原子写，避免两个进程或读写并发把文件写坏。"""
    tmp = path + ".tmp.%d" % os.getpid()
    try:
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(obj, f, ensure_ascii=False, indent=2)
        os.replace(tmp, path)
    except Exception:
        try:
            os.remove(tmp)
        except Exception:
            pass


def acquire_single_instance():
    """Windows 上用命名互斥量做单实例保护；其他平台退化为本地文件锁。"""
    if sys.platform == "win32":
        try:
            k = ctypes.windll.kernel32
            k.CreateMutexW.argtypes = [ctypes.c_void_p, ctypes.c_bool, ctypes.c_wchar_p]
            k.CreateMutexW.restype = ctypes.c_void_p
            h = k.CreateMutexW(None, False, "Local\\weather-desktop-single-instance")
            if k.GetLastError() == 183:  # ERROR_ALREADY_EXISTS
                return None
            return ("mutex", int(h))
        except Exception:
            return object()
    try:
        fd = os.open(LOCK_FILE, os.O_CREAT | os.O_EXCL | os.O_WRONLY)
        os.write(fd, str(os.getpid()).encode())
        return ("file", fd)
    except FileExistsError:
        return None
    except Exception:
        return object()


def release_single_instance(handle):
    if handle is None:
        return
    if isinstance(handle, tuple):
        kind, value = handle
        if kind == "mutex":
            ctypes.windll.kernel32.ReleaseMutex(value)
        elif kind == "file":
            try:
                os.close(value)
                os.remove(LOCK_FILE)
            except Exception:
                pass


def location_for(city, lang):
    c = (city or "").strip()
    if c:
        return c
    return DEFAULT_EN_LOCATION if lang == "en" else ""


def weather_desc(code, data, lang="zh"):
    """优先用 WMO 表按 weatherCode 映射本地化描述；未知码退回服务端 weatherDesc。"""
    entry = WMO.get(int(code or 113))
    if entry:
        return entry[2] if lang == "en" else entry[1]
    fallback = data.get("weatherDesc", [{}])[0].get("value", "") if isinstance(data, dict) else ""
    return fallback or ("Weather" if lang == "en" else "天气")


def fetch_weather(city, unit, lang="zh"):
    """返回 (data, domain, error)。error 为 None 表示成功；HTTP 500 视为城市不存在。"""
    params = "format=j1&lang=%s" % ("en" if lang == "en" else "zh")
    params += "&m" if unit == "C" else "&u"
    loc = location_for(city, lang)
    city_q = urllib.parse.quote(loc) if loc else ""
    last_err = None
    for domain in DOMAINS:
        url = "https://%s/%s?%s" % (domain, city_q, params)
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "weather-desktop/1.0"})
            with urllib.request.urlopen(req, timeout=TIMEOUT) as r:
                data = json.load(r)
            if data.get("current_condition"):
                return data, domain, None
            last_err = "empty response"
        except urllib.error.HTTPError as e:
            body = ""
            try:
                body = e.read().decode("utf-8", "replace").strip().lower()
            except Exception:
                pass
            if (e.code == 500 or e.code == 404) and "location not found" in body:
                return None, None, "not_found"
            last_err = "HTTP %s" % e.code
        except Exception as e:
            last_err = type(e).__name__
        # 只有网络类错误才尝试备用域名；明确 500 是无效城市，立刻返回
    return None, None, last_err or "network"


def describe(data, unit, lang="zh"):
    if not data:
        return TEXT.get(lang, TEXT["zh"])["offline"], ""
    t = TEXT.get(lang, TEXT["zh"])
    c = data["current_condition"][0]
    entry = WMO.get(int(c.get("weatherCode", 113)))
    icon = entry[0] if entry else "☁"
    desc = weather_desc(c.get("weatherCode"), c, lang)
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
    gust_key = "WindGustKmph" if unit == "C" else "WindGustMiles"
    # 取当前时段最接近的 hourly（time 是 HH00），而不是当天第 0 小时
    hour0 = {}
    now_hour = datetime.now().hour
    best = None
    for h in (data.get("weather") or [{}])[0].get("hourly", []):
        try:
            hh = int(h.get("time", "0")) // 100
        except Exception:
            continue
        diff = abs(hh - now_hour)
        if best is None or diff < best[0]:
            best = (diff, h)
    if best:
        hour0 = best[1]
    tip += t["tip_extra"] % (
        c.get("cloudcover", "?"), hour0.get(dew_key, "?"), unit,
        hour0.get(gust_key, "?"), wind_unit, c.get("observation_time", "?"),
    ) + "\n"
    try:
        astro = data["weather"][0]["astronomy"][0]
        moon = astro.get("moon_phase", "")
        tip += t["tip_sun"] % (astro.get("sunrise", "?"), astro.get("sunset", "?"),
                              t["moon_phases"].get(moon, moon)) + "\n"
    except Exception:
        pass
    for d in data.get("weather", [])[:3]:
        t_key = "maxtemp" + unit
        l_key = "mintemp" + unit
        tip += "%s  %s~%s°%s\n" % (
            d.get("date", ""), d.get(l_key, "?"), d.get(t_key, "?"), unit
        )
    return line, tip.rstrip()


def build_pages(data, unit="C", lang="zh"):
    """返回 (pages, auto_indices)：第 0 页当前天气，之后每天一页概要 + 8 页逐小时。"""
    t = TEXT.get(lang, TEXT["zh"])
    if not data:
        return [t["offline"]], [0]
    pages = [describe(data, unit, lang)[0]]
    auto = [0]
    temp_key = "tempC" if unit == "C" else "tempF"
    dew_key = "DewPointC" if unit == "C" else "DewPointF"
    gust_key = "WindGustKmph" if unit == "C" else "WindGustMiles"
    wind_key = "windspeedKmph" if unit == "C" else "windspeedMiles"
    w_unit = "km/h" if unit == "C" else "mph"
    for day in data.get("weather", [])[:3]:
        date = day.get("date", "")
        astro = (day.get("astronomy") or [{}])[0]
        moon = astro.get("moon_phase", "?")
        pages.append("%s  %s~%s°%s  ☀%s~%s  ☾%s~%s  %s%s" % (
            date, day.get("mintemp" + unit, "?"), day.get("maxtemp" + unit, "?"), unit,
            astro.get("sunrise", "?"), astro.get("sunset", "?"),
            astro.get("moonrise", "?"), astro.get("moonset", "?"),
            t["day_moon"], t["moon_phases"].get(moon, moon),
        ))
        auto.append(len(pages) - 1)
        for h in day.get("hourly", []):
            try:
                hh = int(h.get("time", "0")) // 100
            except Exception:
                hh = 0
            pages.append(
                "%s %02d:00  %s°%s  %s  %s%s%% %s%s%%  %s%s%s %s%s  %s%s°" % (
                    date[5:] if len(date) >= 5 else date, hh,
                    h.get(temp_key, "?"), unit,
                    weather_desc(h.get("weatherCode"), h, lang),
                    t["day_rain"], h.get("chanceofrain", "?"),
                    t["day_cloud"], h.get("cloudcover", "?"),
                    t["day_wind"], h.get(wind_key, "?"), w_unit,
                    t["day_gust"], h.get(gust_key, "?"),
                    t["day_dew"], h.get(dew_key, "?"),
                )
            )
    return pages, auto


def hourly_text(data, unit="C", lang="zh"):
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
        cache = load_json(CACHE_FILE, {})
        self.data = cache.get("data")
        self.cache_time = cache.get("time")
        self.domain = "cache"
        self.busy = False
        self.drag = None
        self.pages, self.auto_pages = build_pages(self.data, self.cfg["unit"], self.cfg["lang"])
        self.page_idx = 0
        self.pos = 0.0
        self.anim_after = None
        self.timer_after = None
        self.snap_after = None
        self._anim = None
        self._wheel_accum = 0.0
        self._scroll_base = None
        self._fill = FG
        self._manual_token = None
        self._generation = 0

        self.root = tk.Tk()
        self.root.withdraw()
        self.root.overrideredirect(True)
        self.root.attributes("-topmost", True)
        self.root.attributes("-alpha", 0.92)
        self.root.configure(bg=BG)
        self.root.title("weather-desktop")

        # Segoe UI 做主字体，Tk 9 会自动回退到 emoji；数字/中文更统一
        self.font = tkfont.Font(family="Segoe UI", size=self.cfg["font_size"])
        self.pad_x, self.pad_y = 14, 5
        self.row_h = self.font.metrics("linespace") + 2 * self.pad_y

        self.canvas = tk.Canvas(self.root, bg=BG, highlightthickness=0, bd=0,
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
        try:
            self.canvas.bind("<TouchpadScroll>", self.on_touchpad)
        except tk.TclError:
            pass  # Tk 8.6 没有这个事件

        self.tip = None
        self.tip_win = None
        self.canvas.bind("<Enter>", self._show_tip)
        self.canvas.bind("<Leave>", self._hide_tip)

        self.menu = tk.Menu(self.root, tearoff=0)
        self.refresh_menu()
        self._update_tip()
        self._resize()
        self.root.deiconify()
        self.refresh()
        self.root.after(REFRESH_MS, self.loop)
        self._restart_timer()

    # ---------- 悬浮提示 ----------
    def _update_tip(self):
        self.tip = describe(self.data, self.cfg["unit"], self.cfg["lang"])[1]
        if self.domain == "cache" and self.data and self.cache_time:
            try:
                stamp = datetime.fromisoformat(self.cache_time).strftime("%H:%M")
                self.tip = (self.tip + "\n" + TEXT[self.cfg["lang"]]["cache_age"] % stamp).strip()
            except Exception:
                pass

    def _show_tip(self, event=None):
        self._hide_tip()
        if not self.tip:
            return
        win = tk.Toplevel(self.root)
        win.withdraw()
        win.overrideredirect(True)
        win.attributes("-topmost", True)
        lbl = tk.Label(win, text=self.tip, justify="left", bg="#2b2d31", fg="#e8eaed",
                       font=("Segoe UI", 9), padx=10, pady=8, bd=1, relief="solid")
        lbl.pack()
        win.update_idletasks()
        self.tip_win = win
        x = self.root.winfo_rootx()
        y = self.root.winfo_rooty() - win.winfo_reqheight() - 6
        win.geometry("+%d+%d" % (x, max(0, y)))
        win.deiconify()

    def _hide_tip(self, event=None):
        if self.tip_win is not None:
            try:
                self.tip_win.destroy()
            except Exception:
                pass
            self.tip_win = None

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

    def _show_status(self, text, color=FG):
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
            self.pos = float(int(round(target)))
            self.page_idx = int(self.pos) % n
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
            self.pos = float(int(round(a["to"])))
            self.page_idx = int(self.pos) % n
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
                self._animate_to(nxt)
                return
        self._restart_timer()

    # ---------- 滚轮与触控板 ----------
    def _stop_anim(self):
        self._anim = None
        if self.anim_after:
            self.root.after_cancel(self.anim_after)
            self.anim_after = None

    def _apply_scroll_delta(self, delta, continuous=False):
        """统一处理滚动：delta > 0 表示向上滚（上一页），delta < 0 表示向下滚（下一页）。"""
        n = len(self.pages)
        if n <= 1:
            return
        self._stop_anim()
        if continuous:
            if self._scroll_base is None:
                self._scroll_base = self.pos
                self._wheel_accum = 0.0
            self._wheel_accum += delta
            target = self._scroll_base + self._wheel_accum / WHEEL_UNIT
            # 在边界处丢弃超出的累积量，确保反向滚动立刻生效
            if target < 0.0 or target > n - 1.0:
                target = max(0.0, min(n - 1.0, target))
                self._scroll_base = target
                self._wheel_accum = 0.0
            elif abs(target - self._scroll_base) >= 1.0:
                steps = int(target - self._scroll_base)
                self._scroll_base += steps
                self._wheel_accum -= steps * WHEEL_UNIT
                target = self._scroll_base + self._wheel_accum / WHEEL_UNIT
            self.pos = float(max(0.0, min(n - 1.0, target)))
        else:
            # 一格翻一页：delta > 0 → 上一页，delta < 0 → 下一页
            page_step = -1 if delta > 0 else 1
            self.pos = float(max(0, min(n - 1, round(self.pos) + page_step)))
            self._scroll_base = self.pos
            self._wheel_accum = 0.0
        self.page_idx = int(round(self.pos)) % n
        self._render()
        if self.snap_after:
            self.root.after_cancel(self.snap_after)
        self.snap_after = self.root.after(350, self._wheel_idle)

    def on_wheel(self, event, delta=None):
        if delta is not None:
            # Button-4 = 向上（+1），Button-5 = 向下（-1）
            self._apply_scroll_delta(delta, continuous=False)
            return
        raw = event.delta if hasattr(event, "delta") else 0
        if abs(raw) >= WHEEL_UNIT:
            self._apply_scroll_delta(raw, continuous=False)
        else:
            # 小 delta：与 on_touchpad 同向（正数=向上滚 → 上一页）
            self._apply_scroll_delta(-raw, continuous=True)

    def on_touchpad(self, event):
        """Tk 9 的 <TouchpadScroll>：dy 正数=向上滑 → 上一页。"""
        raw = event.delta
        try:
            _, dy = self.root.tk.splitlist(self.root.tk.call("::tk::PreciseScrollDeltas", raw))
            dy = int(dy)
        except Exception:
            return
        if dy:
            self._apply_scroll_delta(-dy, continuous=True)

    def _wheel_idle(self):
        self.snap_after = None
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
        return t["menu_autostart_off"] if os.path.exists(self._startup_link()) else t["menu_autostart_on"]

    def _startup_link(self):
        startup = os.path.join(
            os.environ.get("APPDATA", ""),
            r"Microsoft\Windows\Start Menu\Programs\Startup"
        )
        return os.path.join(startup, "weather-desktop.lnk")

    # ---------- 位置（支持多屏负坐标） ----------
    def place_bottom_right(self):
        self.root.update_idletasks()
        w = self.canvas.winfo_reqwidth() or self._page_width()
        h = self.row_h
        sw, sh = self.root.winfo_screenwidth(), self.root.winfo_screenheight()
        try:
            u = ctypes.windll.user32
            # SM_XVIRTUALSCREEN / SM_YVIRTUALSCREEN / SM_CXVIRTUALSCREEN / SM_CYVIRTUALSCREEN
            vx, vy = u.GetSystemMetrics(76), u.GetSystemMetrics(77)
            vw, vh = u.GetSystemMetrics(78), u.GetSystemMetrics(79)
        except Exception:
            vx, vy, vw, vh = 0, 0, sw, sh
        pos = self.cfg.get("pos")
        if pos and len(pos) == 2:
            x = max(vx, min(int(pos[0]), vx + vw - w))
            y = max(vy, min(int(pos[1]), vy + vh - h))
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
        self.drag["timer"] = self.root.after(LONG_PRESS_MS, lambda: self._activate_drag())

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
        txt = tk.Text(win, width=56, height=24, bg=BG, fg=FG,
                      font=("Consolas", 10), relief="flat", padx=10, pady=10)
        txt.insert("1.0", hourly_text(self.data, self.cfg["unit"], self.cfg["lang"]))
        txt.configure(state="disabled")
        txt.pack(fill="both", expand=True)
        win.bind("<Escape>", lambda e: win.destroy())

        # 详情面板纯手动滚动：滚轮/触控板交给 Tk Text 自己处理
        def on_wheel(event):
            txt.configure(state="normal")
            txt.yview_scroll(-1 if event.delta > 0 else 1, "units")
            txt.configure(state="disabled")
            return "break"

        txt.bind("<MouseWheel>", on_wheel)
        txt.bind("<Button-4>", lambda e: (txt.configure(state="normal"),
                                          txt.yview_scroll(-1, "units"),
                                          txt.configure(state="disabled"), "break")[2])
        txt.bind("<Button-5>", lambda e: (txt.configure(state="normal"),
                                          txt.yview_scroll(1, "units"),
                                          txt.configure(state="disabled"), "break")[2])

    def reset_position(self):
        self.cfg["pos"] = None
        save_json(DATA_FILE, self.cfg)
        self.place_bottom_right()

    def on_menu(self, event):
        self.refresh_menu()
        self.menu.tk_popup(event.x_root, event.y_root)

    # ---------- 数据 ----------
    def _notify(self, title, message):
        """用 Tk 弹窗提示错误，避免切换城市失败时静默回退。"""
        win = tk.Toplevel(self.root)
        win.title(title)
        win.attributes("-topmost", True)
        win.resizable(False, False)
        tk.Label(win, text=message, justify="left", padx=14, pady=12).pack()
        tk.Button(win, text="OK", command=win.destroy).pack(pady=(0, 10))
        win.bind("<Escape>", lambda e: win.destroy())

    def refresh(self, manual=False):
        # 请求中若用户再次点击，作废旧请求并立刻发新请求；旧请求回来会被 generation 挡掉
        if self.busy:
            if manual:
                self._generation += 1
                self.busy = False
            else:
                return
        self.busy = True
        gen = self._generation
        if manual:
            self._show_status(TEXT[self.cfg["lang"]]["refreshing"], "#9ecbff")

        def worker():
            city = self.cfg.get("city", "")
            unit = self.cfg.get("unit", "C")
            lang = self.cfg.get("lang", "zh")
            try:
                data, domain, error = fetch_weather(city, unit, lang)
                if gen != self._generation:
                    return
                if error == "not_found":
                    self.root.after(0, lambda: self._city_not_found(city, lang, gen))
                    return
                if data:
                    self.data = data
                    self.domain = domain or "cache"
                    self.cache_time = datetime.now().isoformat()
                    save_json(CACHE_FILE, {"data": data, "time": self.cache_time})
                pages, auto = build_pages(self.data, unit, lang)
                t = TEXT[lang]
                if self.domain == "cache" and self.data:
                    pages[0] += "  " + t["cached"]
                stamp = datetime.now().strftime("%H:%M")
                ok = domain is not None
                self.root.after(0, lambda: self.apply(
                    pages, auto, pages[0], domain, stamp, manual, ok, gen
                ))
            except Exception as e:
                if gen == self._generation:
                    self.root.after(0, lambda: self._refresh_failed(manual, gen, str(e)))

        threading.Thread(target=worker, daemon=True).start()

    def _city_not_found(self, city, lang, gen):
        if gen != self._generation:
            return
        t = TEXT[lang]
        self.busy = False
        pages, auto = build_pages(self.data, self.cfg["unit"], lang)
        if self.domain == "cache" and self.data:
            pages[0] += "  " + t["cached"]
        self.apply(pages, auto, pages[0], None, "", False, False, gen)
        # 无效城市不保留在配置里，避免每次刷新都弹窗、也避免一直显示旧缓存
        if city:
            self.cfg["city"] = ""
            save_json(DATA_FILE, self.cfg)
            self._notify(t["city_title"], t["city_invalid"] % city)

    def _refresh_failed(self, manual, gen, err):
        if gen != self._generation:
            return
        t = TEXT[self.cfg["lang"]]
        pages, auto = build_pages(self.data, self.cfg["unit"], self.cfg["lang"])
        if self.domain == "cache" and self.data:
            pages[0] += "  " + t["cached"]
        self.apply(pages, auto, pages[0], None, "", manual, False, gen)
        if manual:
            self._notify(t["menu_refresh"], t["city_error"] % ("", err))

    def apply(self, pages, auto, tip, domain=None, stamp="", manual=False, ok=True, gen=None):
        if gen is not None and gen != self._generation:
            return
        lang = self.cfg["lang"]
        t = TEXT[lang]
        self.pages = pages
        self.auto_pages = auto or [0]
        self.page_idx = 0
        self.pos = 0.0
        self._anim = None
        self._fill = FG
        if manual:
            src = domain if domain in ("wttr.is", "wttr.in") else t["cache_src"]
            token = object()
            self._manual_token = token
            # 只有真正成功才打勾；离线/缓存显示缓存标记即可
            if ok:
                self.pages[0] = self.pages[0] + "  ✓ %s %s" % (src, stamp)

            def restore():
                if self._manual_token is not token:
                    return
                if self.pages:
                    self.pages[0] = self.pages[0].split("  ✓ ")[0]
                self._resize()

            self.root.after(2500, restore)
        self._update_tip()
        self.busy = False
        self._resize()
        self._restart_timer()

    def loop(self):
        self.refresh()
        self.root.after(REFRESH_MS, self.loop)

    def _request_config_change(self):
        """让进行中的旧请求作废，立刻放下 busy 并按新配置刷新。"""
        self._generation += 1
        self.busy = False
        self.refresh()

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

        def save():
            self.cfg.update(city=var.get().strip())
            save_json(DATA_FILE, self.cfg)
            win.destroy()
            self._request_config_change()

        tk.Button(win, text=t["city_save"], command=save).pack(pady=(4, 12))
        e.bind("<Return>", lambda event: save())

    def toggle_unit(self):
        self.cfg["unit"] = "F" if self.cfg["unit"] == "C" else "C"
        save_json(DATA_FILE, self.cfg)
        self._request_config_change()

    def toggle_lang(self):
        self.cfg["lang"] = "en" if self.cfg["lang"] == "zh" else "zh"
        # 保留用户设过的城市
        save_json(DATA_FILE, self.cfg)
        self.refresh_menu()
        self._request_config_change()

    def toggle_autostart(self):
        link = self._startup_link()
        if os.path.exists(link):
            os.remove(link)
        else:
            # 用 .lnk 指向 start.py，避免 .pyw 文件关联被编辑器接管
            try:
                import subprocess
                ps = (
                    "$s=(New-Object -ComObject WScript.Shell).CreateShortcut('%s');"
                    "$s.TargetPath='%s';"
                    "$s.WorkingDirectory='%s';"
                    "$s.Description='weather-desktop';"
                    "$s.Save()"
                ) % (link, os.path.join(HERE, "start.py"), HERE)
                subprocess.run(["powershell", "-NoProfile", "-WindowStyle", "Hidden", "-Command", ps],
                               check=True, timeout=15)
            except Exception as e:
                self._notify(TEXT[self.cfg["lang"]]["menu_autostart_on"], str(e))
        self.refresh_menu()

    def run(self):
        self.root.mainloop()


if __name__ == "__main__":
    handle = acquire_single_instance()
    if handle is None:
        sys.exit(0)
    try:
        WeatherBar().run()
    finally:
        release_single_instance(handle)

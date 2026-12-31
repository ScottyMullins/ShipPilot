"""The program people open on the PC: first-run setup, the workbench and its upkeep in one window."""

import argparse
import json
import os
import sys
import time
import tkinter as tk
import webbrowser
from datetime import datetime
from pathlib import Path
from tkinter import filedialog, messagebox

from core.common import Problem
from pilot import site_names
from pilot.delivery_wizard_field import FieldWindow, stamp
from pilot.delivery_wizard_paint import Card, Meter, Ring, Route, Timeline, amount
from pilot.delivery_wizard_ui import AMBER, EDGE, INK, SUB, TEAL, problem

HOSTED_URL = os.environ.get("SHIPPILOT_ORIGIN", "")
ROLES = {
    "desk": ("单机工作台", "只用这一台电脑，断网也能办理业务。", "启动工作台", "screen"),
    "hub": ("中央机", "管几台工位：派单、签收和备份都在这里。", "启动中央服务", "hub"),
    "node": ("联网工位", "从中央机领任务，录完自动传回去。", "启动联网工位", "station"),
}
SIDE = {"hub": ("supervisor", "打开主管工作台"), "node": ("station_desk", "打开岗位工作台")}
RESULTS = {"PASS": "通过", "WARN": "提醒", "FAIL": "异常", "SKIP": "跳过"}
STEPS = ("选用途", "检查电脑", "部署", "启动")
PARTS = (
    ("footage", "录像与原件", TEAL),
    ("database", "数据库", "#2c4a86"),
    ("backup", "备份", "#9fb3d9"),
    ("program", "程序", INK),
    ("other", "其他记录", "#75839a"),
    ("free", "还能用", "#e3e8ef"),
)
TROUBLE = {
    "START": "没能启动。请到「体检」里查看原因。",
    "DATABASE_BUSY": "数据库还没关好，请稍等一分钟再启动。",
}


def options(role, host, port, bundle):
    values = {"role": role}
    if role == "hub":
        if not host.strip():
            raise ValueError("请填写中央机的固定私网地址。单机演练可用 127.0.0.1。")
        if not port.isascii() or not port.isdigit() or len(port) > 5 or not 1024 <= int(port) <= 65535:
            raise ValueError("端口应为 1024 到 65535 之间的整数。")
        values.update(host=host.strip(), port=int(port))
    elif role == "node":
        if not bundle.strip():
            raise ValueError("请先选择中央机签发的工位配对文件。")
        values["bundle"] = bundle.strip()
    elif role != "desk":
        raise ValueError("请重新选择设备用途。")
    return values


def ago(moment, now=None):
    """How long ago something happened, in the largest unit that fits."""
    minutes = max(0, int(((now or time.time()) - moment) // 60))
    if minutes < 1:
        return "刚刚"
    if minutes < 60:
        return f"{minutes} 分钟前"
    return f"{minutes // 60} 小时前" if minutes < 2880 else f"{minutes // 1440} 天前"


class Wizard(FieldWindow):
    def __init__(self, root, api, ops):
        super().__init__(root, api, ops)
        self.saved = {}
        self.role = "desk"
        self.settings = {"host": "127.0.0.1", "port": "8743", "bundle": ""}
        self.typed: dict = {}
        self.fields: dict = {}
        self.build = {}
        self.trusted = False
        self.programs: dict = {}
        self.fell = self.watching = False
        self.setup_code = ""
        self.address = ""
        self.health: dict = {}
        self.copies = None
        self.disk: dict = {}
        self.log: list = []
        self.start()
        if self.saved:
            self.figure_out()
            self.signpost()
            self.ready()

    def lay(self):
        """Which stops the line has depends on what this PC does."""
        first = ("start", "启动" if self.saved else "首次部署", self.start)
        items = [first, ("health", "体检", self.diagnostics)]
        if self.saved:
            if self.saved["role"] == "hub":
                items.append(("invite", "工位配对", self.issue_page))
            items.append(("space", "数据与空间", self.space))
            if self.saved["role"] != "node":
                items.append(("backup", "备份", self.backup))
        items += [
            ("field", "现场验收", self.field),
            ("verify", "交接包", self.verify_page),
            ("version", "版本", self.versions),
        ]
        if [key for key, *_ in items] != list(self.nav):
            self.stops(items)

    def start(self):
        try:
            self.build = self.api.version()
            self.caption(self.version_text, "版本 " + self.build["current"])
            self.saved = self.api.profile() or {}
            self.pending: dict = {} if self.saved else getattr(self.api, "pending_setup", dict)()
            if self.pending:
                self.role = self.pending["role"]
                if self.role == "hub":
                    self.settings.update(host=self.pending["host"], port=self.pending["port"])
                    self.vars.clear()
            self.trusted = True
        except Exception as e:
            self.trusted = False
            self.saved = {}
            self.lay()
            self.page("start", "暂时读不到部署信息", "为了保护已有资料，现在**不能重新初始化**。")
            self.tip("请检查**安装位置**、**Windows 账户**和**数据目录的权限**，然后重新读取。")
            self.notice(problem(e), True)
            row = self.row(top=20)
            self.button(row, "重新读取", self.start, "retry", type_="primary", big=True)
            return
        self.lay()
        if self.saved:
            self.role = self.saved["role"]
            self.learn_names()
            self.signpost()
            self.ready()
        else:
            self.pick_role(self.role)

    # First run

    def steps(self, now):
        """Where the person is in the four steps of the first run."""
        from pilot.delivery_wizard_paint import Course

        marks = [(name, "PASS" if i < now else "NOW" if i == now else "") for i, name in enumerate(STEPS)]
        course = Course(self, self.body, [(f"第 {now + 1} 步，共 4 步", marks)])
        course.pack(fill="x", pady=(self.px(16), 0))

    def pick_role(self, role):
        if self.saved or not self.trusted:
            return
        for key in self.settings:
            if key in self.vars:
                self.settings[key] = self.vars[key].get()
        self.role = role
        self.page("start", "这台电脑用来做什么？", "选好以后先检查电脑，**不会马上写入数据**。")
        self.steps(0)
        if self.pending:
            self.tip("上次的部署没有做完。请**沿用原来的用途和目录**继续。")
        box = self.row(top=8)
        for i, (key, (title, hint, _, icon)) in enumerate(ROLES.items()):
            if self.pending and key != self.pending["role"]:
                continue
            box.columnconfigure(i, weight=1, uniform="role")
            card = Card(self, box, icon, title, hint, lambda k=key: self.pick_role(k), key == role)
            self.caption(card, title)
            card.grid(row=0, column=i, sticky="ew", padx=(0, self.px(12) if i < 2 else 0))
            self.actions["role_" + key] = card
            self.controls.append(card)
        if role == "hub":
            box = self.panel("中央机的地址")
            self.input(box, "host", "这台电脑的固定私网地址（IPv4）", self.settings["host"])
            self.input(box, "port", "端口", self.settings["port"])
            self.tip("要让其他工位连进来，请填**固定私网地址**。127.0.0.1 只能本机自己用。")
        elif role == "node" and self.pending.get("bound"):
            self.tip(
                f"已登记工位 {self.pending['station']}。请继续完成本机配置，**不用再次配对**。", "good"
            )
        elif role == "node":
            box = self.panel("和中央机配对")
            self.input(
                box,
                "bundle",
                "一次性配对文件",
                self.settings["bundle"],
                lambda: filedialog.askopenfilename(
                    parent=self.tk, title=self.tr("选择由中央机签发的配对文件")
                ),
            )
            self.tip("请确认文件来自**你信任的中央机**，不要在公共群聊里转发。")
        row = self.row(top=22)
        self.button(row, "检查电脑", self.check, "check", type_="primary", big=True)
        self.remote(row)

    def remote(self, row):
        self.button(row, "打开云端工作台", self.open_remote, "remote", big=True)
        self.note(
            self.row(top=9),
            "只在远程办公时用云端。**云端和本机分开保存账号和数据**，不会自动上传。",
            size=14,
        )

    def open_remote(self):
        from core.origin import site_host
        try:
            site_host(HOSTED_URL)
        except ValueError:
            self.notice("Configure SHIPPILOT_ORIGIN with your managed HTTPS site.", True)
            return
        try:
            if not webbrowser.open_new_tab(HOSTED_URL + "/"):
                raise OSError()
        except (OSError, webbrowser.Error):
            self.notice("未能启动默认浏览器，请手动访问 " + HOSTED_URL, True)

    def check(self):
        if not self.trusted or self.saved:
            self.start()
            return
        for key, var in self.vars.items():
            if key in self.settings:
                self.settings[key] = var.get().strip()
        try:
            args = (
                {"role": "node", "bundle": ""}
                if self.pending.get("bound")
                else options(self.role, **self.settings)
            )
        except ValueError as e:
            self.notice(problem(e), True)
            return
        self.run(
            "正在检查这台电脑，请稍候…",
            lambda: self.api.check(**args),
            lambda result: self.show_check(result, args),
        )

    def show_check(self, result, args):
        ok = (
            result["ok"]
            and bool(result["checks"])
            and not any(c["status"] == "FAIL" for c in result["checks"])
        )
        self.page(
            "start",
            "这台电脑可以用" if ok else "先处理标红的几项",
            "下一步核对部署信息，**确认以后才会写入**。"
            if ok
            else "处理好以后点**重新检查**，不会影响已有数据。",
        )
        self.steps(1)
        self.checks(result, self.row(top=6))
        row = self.row(top=20)
        if ok:
            self.button(
                row, "核对部署信息", lambda: self.confirm(args), "confirm", type_="primary", big=True
            )
        self.button(
            row,
            "重新检查",
            lambda: self.run(
                "正在重新检查…",
                lambda: self.api.check(**args),
                lambda result: self.show_check(result, args),
            ),
            "retry",
            big=True,
        )
        self.button(row, "返回", self.start, "back", big=True)

    def checks(self, result, parent):
        """The ring shows the whole at a glance. The list says what to do, trouble first."""
        order = {"FAIL": 0, "WARN": 1, "SKIP": 2, "PASS": 3}
        rows = sorted(result["checks"], key=lambda c: order[c["status"]])
        side = tk.Frame(parent, bg=parent["bg"])
        side.pack(side="left", anchor="n", padx=(0, self.px(30)))
        Ring(self, side, [c["status"] for c in reversed(rows)]).pack(pady=(self.px(6), 0))
        box = tk.Frame(parent, bg=parent["bg"])
        box.pack(side="left", fill="x", expand=True)
        for i, item in enumerate(rows):
            if i:
                self.row(box, top=9, bg=EDGE).configure(height=1)
            line = self.row(box, top=9 if i else 0)
            self.label(line, RESULTS[item["status"]], 14, self.tone(item["status"]), True).pack(
                side="right"
            )
            self.wrap(self.label(line, item["label"], 16, INK, True)).pack(
                side="left", expand=True, fill="x"
            )
            self.note(box, item["detail"], SUB, top=2, size=14)

    def confirm(self, args):
        self.page("start", "核对一下，没问题就部署", "确认以后**本机用途就固定了**，请先看清楚。")
        self.steps(2)
        folder = {"desk": "ShipPilot", "hub": "ShipPilotDeploy", "node": "ShipPilotDeploy"}[self.role]
        self.figures(
            [
                ("用途", ROLES[self.role][0], ROLES[self.role][1]),
                ("版本", self.build["current"], "装在 " + self.build["root"]),
                ("数据放在", folder, "当前 Windows 账户的本地目录，和程序分开。"),
            ]
        )
        if self.role == "hub":
            self.note(self.body, f"服务地址　{args['host']}:{args['port']}", INK, top=16)
        elif self.role == "node" and self.pending.get("bound"):
            self.note(self.body, "沿用已登记工位　" + self.pending["station"], INK, top=16)
        elif self.role == "node":
            self.note(self.body, "配对文件　" + args["bundle"], INK, top=16)
            self.tip("请先**启动中央服务**。配对成功以后，请删掉这份一次性文件。")
        if self.role == "node":
            self.note(self.body, "仓库和工位的名称**跟着中央机走**，不用在这里填。", top=16)
        elif getattr(self.api, "kept_names", lambda: None)() is not None:
            self.note(self.body, "仓库和工位的名称**沿用以前填的**，主管能在网页里改。", top=16)
        else:
            self.name_form()
        row = self.row(top=14)
        self.button(row, "确认部署", lambda: self.deploy(args), "deploy", type_="primary", big=True)
        self.button(row, "返回修改", lambda: (self.keep_names(), self.start()), "back", big=True)
        if self.role == "hub":
            self.tip(
                "部署时会建好中央库并**做第一份备份**。跨机使用还要**单独设置防火墙**，并把备份存到另一台电脑。"
            )
        elif self.role == "desk":
            self.tip("以前用过的话，**原来的账号和密码继续有效**，不用重新创建。", "good")

    def name_form(self):
        """One column each for the place, shipping and returns. An empty field shows the code, as before."""
        box = self.panel("给仓库和工位起个名字", top=14)
        self.note(box, "可以不填，留空就显示编号。以后**主管能在网页里改**。", top=2)
        line = self.row(box)
        self.fields = {}
        for i, (code, label) in enumerate(site_names.LABELS.items()):
            line.columnconfigure(i // 2, weight=1, uniform="name")
            cell = tk.Frame(line, bg=line["bg"])
            cell.grid(row=i % 2, column=i // 2, sticky="ew", padx=(0, self.px(16) if i < 4 else 0))
            self.fields[code] = self.input(
                cell, "name_" + code, label + "　" + code, self.typed.get(code, "")
            )

    def keep_names(self):
        for code in site_names.CODES:
            if "name_" + code in self.vars:
                self.typed[code] = self.vars["name_" + code].get()

    def deploy(self, args):
        self.keep_names()
        try:
            names = {} if self.role == "node" else site_names.clean(self.typed)
        except Problem as e:
            self.notice(site_names.explain(e), True)
            if e.field in self.fields:
                self.fields[e.field].focus_set()
            return
        extra = {"names": names} if names else {}
        self.run("正在部署，请不要关闭窗口…", lambda: self.api.deploy(**args, **extra), self.deployed)

    def deployed(self, result):
        self.saved = result
        self.settings["bundle"] = ""
        self.lay()
        self.learn_names()
        self.signpost()
        self.ready()
        self.notice("部署好了，现在可以启动。")

    # Start

    def units(self):
        """The programs this PC can run: its own service first, then the workbench on top of it."""
        role = self.saved["role"]
        own = (role, "launch", ROLES[role][2])
        return [own] if role == "desk" else [own, ("desk", *SIDE[role])]

    def up(self, unit):
        program = self.programs.get(unit)
        return bool(program and program.get("ready"))

    def ready(self):
        cfg = self.saved
        role = cfg["role"]
        units = self.units()
        on = [u for u, *_ in units if u in self.programs]
        waiting = [u for u in on if not self.up(u)]
        heading = "正在启动…" if waiting else "已经打开" if on else "可以开工"
        words = (
            "第一次启动要建数据库，大约需要一分钟。"
            if waiting
            else "工作台在**自己的窗口**里。关闭这个程序，**工作台也会停止**，在录的包裹请先封存。"
            if on
            else "点下面的按钮，工作台会在**自己的窗口**里打开，不用浏览器，也没有黑色窗口。"
        )
        self.page("start", heading, words, above=ROLES[role][0])
        self.mark("start", "PASS" if on and not waiting else "FAIL" if self.fell else "")
        route = Route(self, self.body, self.places(role))
        route.pack(fill="x", pady=(self.px(26), self.px(4)))
        if self.setup_code:
            self.first_code()
        row = self.row(top=14)
        for unit, key, text in units:
            main = type_ = "primary" if unit == units[0][0] or units[0][0] in on else "plain"
            if unit in self.programs:
                if unit == "desk" and self.up("desk"):
                    self.button(row, "显示工作台窗口", self.show_page, "show", type_=main, big=True)
                self.button(
                    row,
                    "停止" if len(units) == 1 else "停止" + ("工作台" if unit == "desk" else "服务"),
                    lambda u=unit: self.halt(u),
                    "stop_" + unit,
                    big=True,
                    enabled=self.up(unit),
                )
            else:
                self.button(row, text, lambda u=unit: self.launch(u), key, type_=type_, big=True)
        self.remote(row)
        self.figures(self.summary())
        if self.log:
            self.board()

    def places(self, role):
        up, desk = self.up(role), self.up("desk")
        here = dict(icon=ROLES[role][3], on=up, name="这台电脑" if role == "desk" else ROLES[role][0])
        here["note"] = "正在运行" if up else "正在启动" if role in self.programs else "等你启动"
        if self.names.get(self.station):
            here["name"] = self.own(self.station)
        if role == "desk":
            free = self.disk.get("free")
            return [
                here,
                dict(
                    icon="data",
                    name="本机数据库",
                    on=up,
                    link="on" if up else "off",
                    note=f"{amount(free)} 可用" if free else "只存在这台电脑",
                ),
                dict(icon="cloud", name="云端", note="单独登录，不影响本机"),
            ]
        far = dict(icon="hub", name="中央机", note=f"{self.saved['host']}:{self.saved['port']}", on=None)
        near = dict(
            icon="screen",
            name="主管工作台" if role == "hub" else "岗位工作台",
            on=desk,
            link="on" if desk else "off",
            note="已经打开" if desk else "启动后可打开",
        )
        if role == "hub":
            return [here, near, dict(icon="station", name="联网工位", note="在「工位配对」里签发文件")]
        return [near | {"link": ""}, here | {"link": "on" if up else "off"}, far]

    def first_code(self):
        box = self.tip("第一次使用要创建管理员。在登录页填写这个**初始化码**，它只显示这一次。", "good")
        line = self.row(box.winfo_children()[-1], top=8)
        code = tk.Entry(
            line,
            font=("Consolas", -self.px(21), "bold"),
            fg=INK,
            bd=0,
            highlightthickness=0,
            readonlybackground="#ffffff",
            justify="center",
            width=len(self.setup_code) + 2,
        )
        code.insert(0, self.setup_code)
        code.configure(state="readonly")
        code.pack(side="left", ipady=self.px(7), padx=(0, self.px(10)))
        self.button(line, "复制", self.copy_code, "copy_code")

    def copy_code(self):
        self.tk.clipboard_clear()
        self.tk.clipboard_append(self.setup_code)
        self.notice("已复制初始化码。")

    def summary(self):
        copies = self.copies["items"] if self.copies else []
        report = getattr(self, "report", None) or {}
        done = sum(c["status"] == "PASS" for c in report.get("cases", []))
        items = [
            (
                "版本",
                self.build["current"],
                "可以回退到 " + self.build["previous"] if self.build["previous"] else "没有更早的版本",
            )
        ]
        if self.saved["role"] != "node":
            items.append(
                (
                    "备份",
                    f"{len(copies)}|份",
                    "最近一次 " + ago(copies[0]["at"]) if copies else "启动以后每 10 分钟自动备份",
                )
            )
        free = self.disk.get("free")
        items.append(
            (
                "可用空间",
                amount(free).replace(" ", "|") if free else "—",
                "录像最占空间，低于 2 GB 请先清理",
            )
        )
        items.append(
            (
                "现场验收",
                f"{done} / {len(report['cases'])}" if report else "—",
                self.field_name() if report else "还没打开验收记录",
            )
        )
        return items

    def board(self):
        """What happened since the program was opened, newest first."""
        box = self.row(top=24, bg=INK)
        inner = self.row(box, top=8, bottom=12, pad=18)
        for i, (moment, text) in enumerate(self.log[:6]):
            if i:
                self.row(inner, top=6, bg="#2f415c").configure(height=1)
            line = self.row(inner, top=6)
            self.label(line, moment, 15, "#9aabc2").pack(side="left", padx=(0, self.px(18)))
            self.wrap(self.label(line, text, 15, "#ffffff", not i)).pack(side="left", fill="x", expand=True)

    def happened(self, text):
        self.log.insert(0, (datetime.now().strftime("%H:%M"), text))
        del self.log[20:]

    def launch(self, unit):
        name = {"desk": "工作台", "hub": "中央服务", "node": "工位程序"}[unit]
        job = self.api.launch if unit == self.saved["role"] else (lambda: self.api.launch("desk"))

        def begun(program):
            self.programs[unit] = dict(program=program, ready=False, name=name)
            self.fell = False
            self.happened(name + "正在启动")
            self.ready()
            self.watch()

        self.run("正在启动…", job, begun)

    def watch(self):
        """Take in what the running programs report. Runs on Tk's thread."""
        if not self.programs:
            return
        news = None
        for unit, row in list(self.programs.items()):
            for report in row["program"].news():
                news = self.heard(unit, row, report) or news
        if news:
            if self.section == "start" and not self.busy:
                self.ready()
            self.notice(*news)
        if self.programs and not self.watching:
            self.watching = True
            self.tk.after(250, self.look_again)

    def look_again(self):
        self.watching = False
        self.watch()

    def heard(self, unit, row, report):
        """Act on one report. Returns what the status line should say, if anything changed."""
        if "ended" in report:
            del self.programs[unit]
            if unit == "desk":
                self.address = self.setup_code = ""
                self.put_away()
            bad = report["ended"] and not row.get("asked")
            self.fell = bool(bad)
            self.happened(row["name"] + "意外停止" if bad else row["name"] + "已停止")
            self.mark("start", "FAIL" if bad else "")
            return row.get("error") or TROUBLE["START"] if bad else row["name"] + "已停止。", bool(bad)
        if report.get("error"):
            row["error"] = TROUBLE.get(report["error"], report["error"])
            return None
        if row["ready"]:
            return None
        row["ready"] = True
        self.happened(row["name"] + "可以用了")
        if unit == "desk":
            self.address, self.setup_code = report.get("url", ""), report.get("setup") or ""
        self.figure_out()
        self.signpost()
        return self.opened() if unit == "desk" else (row["name"] + "可以用了。", False)

    def opened(self):
        try:
            how = self.api.show(self.address)
            return (
                "工作台窗口已打开。"
                if how == "window"
                else "没有找到 Edge 或 Chrome，已用默认浏览器打开。",
                False,
            )
        except (OSError, ValueError):
            return "没能打开工作台窗口，请手动访问 " + self.address, True

    def put_away(self):
        """Without the workbench its window has nothing to show."""
        hide = getattr(self.api, "hide", None)
        if hide:
            hide()

    def show_page(self):
        self.notice(*self.opened())

    def halt(self, unit):
        row = self.programs.get(unit)
        if row:
            row["asked"], row["ready"] = True, False
            row["program"].stop()
            self.happened(row["name"] + "正在停止")
            self.ready()
            self.notice("正在保存并停止，请稍候…")

    def close(self):
        if self.busy:
            super().close()
            return
        if not self.programs:
            self.tk.destroy()
            return
        if not messagebox.askyesno(
            self.tr("停止并关闭"),
            self.tr("工作台还在运行。关闭程序会一起停止，正在录的包裹请先封存。现在关闭吗？"),
            parent=self.tk,
            default="no",
        ):
            return
        self._running(True)
        self.notice("正在保存并停止，完成后窗口会自己关闭…")
        for row in self.programs.values():
            row["asked"] = True
            row["program"].stop()
        self.leave(time.monotonic() + 45)

    def leave(self, limit):
        if any(row["program"].alive() for row in self.programs.values()) and time.monotonic() < limit:
            self.tk.after(200, lambda: self.leave(limit))
        else:
            self.put_away()
            self.tk.destroy()

    def folders(self):
        return {key: Path(self.saved[key]) for key in ("business", "hub", "node") if self.saved.get(key)}

    def figure_out(self):
        """Read the numbers for the start page in the background. Missing data is not an error here."""
        look = getattr(self.api, "glance", None)
        if look:
            self.copies, disk = look(self.saved)
            self.disk.update(disk)
        self.learn_names()

    def learn_names(self):
        """The names people gave this place. They can change in the workbench at any time."""
        look = getattr(self.api, "naming", None)
        if look:
            found = look(self.saved)
            self.names, self.station = found["names"], found["station"]

    # Upkeep

    def diagnostics(self):
        if not self.saved:
            self.page(
                "health", "部署以后再体检", "体检会核对**数据目录**和**已部署的组件**，不用停止业务。"
            )
            self.tip("还没有读到有效的部署信息。请先完成**首次部署**。")
            return
        found = self.health.get("checks", [])
        bad = sum(c["status"] == "FAIL" for c in found)
        warn = sum(c["status"] == "WARN" for c in found)
        heading = (
            "看看这台电脑状态怎么样"
            if not found
            else f"有 {bad} 项要马上处理"
            if bad
            else f"有 {warn} 项要留意"
            if warn
            else "一切正常"
        )
        words = "核对电脑环境、数据目录和已部署的组件，**不用停止业务**。"
        self.page("health", heading, self.health.get("when", "") + words)
        row = self.row(top=18)
        self.button(
            row,
            "再体检一次" if found else "开始体检",
            self.run_diagnostics,
            "diagnose",
            type_="primary",
            big=True,
        )
        self.button(row, "导出诊断包", self.export_diagnostics, "export", big=True)
        if not found:
            Ring(self, self.body, []).pack(anchor="w", pady=(self.px(26), 0))
        else:
            self.checks(self.health, self.row(top=26))
        self.tip("诊断包只给**授权的维护人员**，请通过可信的渠道交接。")

    def export_diagnostics(self):
        out = filedialog.asksaveasfilename(
            parent=self.tk,
            title=self.tr("另存新诊断包"),
            filetypes=[("ZIP", "*.zip")],
            defaultextension=".zip",
            initialfile=f"WH1-diagnostics-{stamp()}.zip",
        )
        if out:
            self.run_diagnostics(Path(out))

    def run_diagnostics(self, out=None):
        cfg = self.saved
        place = {"role": cfg["role"], "host": cfg["host"] or "127.0.0.1", "port": cfg["port"] or 8743}

        def work():
            computer = self.api.check(**place)["checks"]
            return computer, self.ops.diagnose(**self.folders(), out=out)

        def show(results):
            computer, data = results
            rows = computer + [c for c in data["checks"] if c["status"] != "SKIP"]
            self.health = dict(checks=rows, when=datetime.now().strftime("%H:%M") + " 检查过。")
            failures = sum(r["status"] == "FAIL" for r in rows)
            warnings = sum(r["status"] == "WARN" for r in rows)
            self.diagnostics()
            self.mark("health", "FAIL" if failures else "WARN" if warnings else "PASS")
            if out:
                self.save_digest(data["package_sha256"])
            summary = f"体检完成。异常 {failures} 项，提醒 {warnings} 项。"
            self.notice(summary + ("诊断包已保存到 " + str(out) if out else ""), bool(failures))

        self.run("正在逐项核对…", work, show)

    def space(self):
        self.page(
            "space", "数据放在哪，还剩多少", "**录像最占空间**。数据和程序分开放，升级程序不会动到数据。"
        )
        if not self.disk.get("sizes"):
            self.button(self.row(top=18), "算一算占用", self.measure, "measure", type_="primary", big=True)
        else:
            sizes = self.disk["sizes"] | {"free": self.disk["free"]}
            used = [(sizes[key], color) for key, _, color in PARTS]
            Meter(self, self.body, used).pack(fill="x", pady=(self.px(24), 0))
            box = self.row(top=14)
            for i, (key, name, color) in enumerate(PARTS):
                box.columnconfigure(i, weight=1, uniform="part")
                cell = tk.Frame(box, bg=box["bg"])
                cell.grid(row=0, column=i, sticky="new")
                tk.Frame(cell, bg=color, height=self.px(5), width=self.px(26)).pack(
                    anchor="w", pady=(0, self.px(5))
                )
                self.label(cell, name, 14, SUB).pack(anchor="w")
                self.label(cell, amount(sizes[key]), 20, INK, True).pack(anchor="w")
            if not self.disk["complete"]:
                self.note(self.body, "文件很多，这里只算了一部分。", AMBER, top=10, size=14)
            self.button(self.row(top=18), "重新计算", self.measure, "measure")
        box = self.panel("每样东西放在哪里", top=26)
        names = {"business": "业务数据", "hub": "中央库", "node": "工位数据"}
        places = [(names[k], p, k) for k, p in self.folders().items()] + [
            ("程序", Path(self.build["root"]), "program")
        ]
        for name, folder, key in places:
            line = self.row(box, top=10)
            self.button(line, "打开文件夹", lambda f=folder: self.reveal(f), "open_" + key, side="right")
            self.label(line, name, 15, INK, True).pack(anchor="w")
            self.wrap(self.label(line, str(folder), 14, SUB)).pack(fill="x")
        self.tip("请**不要手动删除或移动**里面的文件。证据和回执要一起保存才有效。")

    def reveal(self, folder):
        while not folder.exists() and folder != folder.parent:
            folder = folder.parent
        if hasattr(os, "startfile"):
            os.startfile(folder)
        self.notice("已打开 " + str(folder))

    def measure(self):
        def show(result):
            self.disk = result
            self.space()
            low = result["free"] < 2 * 1024**3
            self.mark("space", "WARN" if low else "PASS")
            self.notice("空间不足 2 GB，请先清理磁盘。" if low else "计算完成。", low)

        paths = self.folders()
        self.run(
            "正在计算占用，文件多时要十几秒…",
            lambda: self.ops.space(**paths, program=self.build["root"]),
            show,
        )

    def backup(self):
        items = self.copies["items"] if self.copies else []
        if not items:
            self.page(
                "backup", "还没有备份", "工作台**第一次启动时**会做一份，之后**每 10 分钟**自动备份。"
            )
            Timeline(self, self.body, [], "最早", "现在").pack(fill="x", pady=(self.px(30), 0))
        else:
            now = time.time()
            oldest = items[-1]["at"]
            fresh = now - items[0]["at"] < 1200
            self.page(
                "backup",
                "最近一次在 " + ago(items[0]["at"], now),
                "工作台开着的时候**每 10 分钟**自动备份一次，自动和手动**各留 14 份**。",
            )
            span = max(now - oldest, 1)
            moments = [((i["at"] - oldest) / span, i["manual"]) for i in reversed(items)]
            Timeline(self, self.body, moments, "最早 " + ago(oldest, now), "现在").pack(
                fill="x", pady=(self.px(30), 0)
            )
            manual = sum(i["manual"] for i in items)
            self.figures(
                [
                    ("一共", f"{len(items)}|份", f"自动 {len(items) - manual} 份，手动 {manual} 份"),
                    (
                        "占用空间",
                        amount(sum(i["bytes"] for i in items)).replace(" ", "|"),
                        "和业务数据在同一块磁盘",
                    ),
                    ("核对过", f"{sum(i['verified'] for i in items)}|份", "备份完会马上核对能不能用"),
                ],
                top=14,
            )
            self.mark(
                "backup",
                "FAIL" if self.copies["failed"] else "PASS" if fresh or not self.programs else "WARN",
            )
            if self.copies["failed"]:
                self.tip(
                    "**上一次备份没有成功。**请检查磁盘空间，再到工作台的「备份与恢复」里核对。", "bad"
                )
        central = (self.copies or {}).get("central")
        if central:
            box = self.panel("中央库的备份")
            last = "最近一次 " + ago(central["last"]) if central["last"] else "还没有成功过"
            self.note(box, f"成功 {central['count']} 次，{last}。", INK, top=2)
            if central["failed"]:
                self.tip("**中央库的上一次备份没有成功。**请检查备份目录和磁盘空间。", "bad")
        self.tip(
            "要**立即备份**或**恢复**，请在工作台里用管理员账号打开「备份与恢复」。恢复要**另一位管理员**同意。",
            "good",
        )
        self.tip("**备份和数据在同一台电脑上。**电脑坏了会一起丢，请定期另存到移动硬盘。")
        self.button(self.row(top=18), "刷新", self.reread, "refresh")

    def reread(self):
        def show(_):
            self.signpost()
            self.backup()
            self.notice("已更新。")

        self.run("正在读取备份记录…", self.figure_out, show)

    def issue_page(self):
        self.page(
            "invite", "给一台工位发配对文件", "文件**只能用一次**。重新签发以后，之前没用过的那份会失效。"
        )
        panel = self.panel("发给哪台工位")
        self.choice(panel, "station", [(s, self.own(s, True)) for s in site_names.STATIONS], "ST-03")
        self.note(
            panel, "**ST** 是发货工位，**RC** 是退货工位。已经登记的工位不会被替换。", top=12, size=14
        )
        self.tip("文件里有**一次性凭据**，只能交给那台电脑，不要发到群里。")
        row = self.row(top=20)
        self.button(row, "选择保存位置", self.issue, "save_invite", type_="primary", big=True)

    def issue(self):
        station = self.vars["station"].get()
        dest = filedialog.asksaveasfilename(
            parent=self.tk,
            title=self.tr("保存到受控介质"),
            filetypes=[("JSON", "*.json")],
            defaultextension=".json",
            initialfile=station + "-" + stamp() + ".json",
        )
        if dest:

            def issued(expiration):
                self.issue_page()
                until = datetime.fromtimestamp(expiration).strftime("%Y-%m-%d %H:%M:%S")
                self.notice(self.own(station + " 配对文件已生成。有效期至 " + until, True))

            self.run("正在核对登记状态…", lambda: self.api.invite(station, dest), issued)

    def versions(self):
        try:
            self.build = self.api.version()
        except Exception as e:
            self.page("version", "暂时读不到版本", "请重新打开程序，或检查安装位置。")
            self.notice(problem(e), True)
            self.button(self.row(top=18), "重试读取", self.versions, "retry", big=True)
            return
        info = self.build
        self.page(
            "version",
            "正在用 " + info["current"],
            "切换版本**不会改动业务数据**，但要先停止工作台并做好备份。",
        )
        places = [dict(icon="tick", name=info["current"], note="正在使用", on=True)]
        if info["previous"]:
            places.insert(0, dict(icon="data", name=info["previous"], note="可以回退", on=False))
            places[-1]["link"] = "on"
        places.append(dict(icon="arrow", name="下一个版本", note="运行新的安装程序"))
        Route(self, self.body, places).pack(fill="x", pady=(self.px(26), 0))
        news = getattr(self.ops, "changes", lambda *_: [])(self.language)
        if news:
            box = self.panel("这一版有什么不同")
            for point, detail in news:
                self.note(box, "**" + point + "** " + detail, top=8)
        self.tip("升级前请核对安装程序的**来源、签名和摘要**，关闭这个程序以后再安装到原来的位置。")
        if info["previous"]:
            self.tip("回退只换程序，**不能代替数据恢复**。请先封存在录的包裹，并确认备份可用。")
            self.button(
                self.row(top=18), "回退至上一版本", self.rollback, "rollback", type_="danger", big=True
            )

    def rollback(self):
        if self.programs:
            self.notice("请先停止工作台，再回退版本。", True)
            return
        if self.api.version() != self.build:
            self.versions()
            self.notice("版本信息发生变化，请重新核对。", True)
            return
        if not messagebox.askyesno(
            self.tr("确认回退"),
            self.tr("确认已停止相关程序并完成备份？将切换到 " + self.build["previous"] + "。"),
            parent=self.tk,
            default="no",
        ):
            return

        def finished(_):
            self.closed_version = True
            self.page(
                "version",
                "已经换回上一个版本",
                "请**关闭这个窗口再重新打开**，核对版本并体检一次。",
                "已完成回退。",
            )
            for button in self.nav.values():
                button.configure(state="disabled")
            self.button(self.row(top=18), "关闭程序", self.close, "close", type_="primary", big=True)

        self.run("正在核查运行状态并切换版本，请耐心等待…", self.api.rollback, finished)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--self-test", action="store_true")
    args = parser.parse_args()
    if sys.platform == "win32":
        import ctypes

        ctypes.windll.user32.SetProcessDPIAware()
        # Without a name of its own, the window would share Python's place and icon in the task bar.
        ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("ShipPilot.Window")
    root = tk.Tk()
    root.withdraw()
    try:
        from pilot import delivery, delivery_ops

        if args.self_test:
            from types import SimpleNamespace

            isolated = SimpleNamespace(
                version=lambda: dict(current="检查", previous="", root="."), profile=lambda: None
            )
            app = Wizard(root, isolated, delivery_ops)
            root.update()
            for screen in ("role_hub", "role_node", "role_desk"):
                app.actions[screen].invoke()
                root.update()
            if not app.trusted or len(app.nav) != 5 or not app.actions:
                raise RuntimeError("Wizard startup failed")
            print(json.dumps({"wizard": True, "screens": len(app.nav), "configured": bool(app.saved)}))
            root.destroy()
            return
        Wizard(root, delivery, delivery_ops)
        root.deiconify()
        root.mainloop()
    except Exception:
        if not args.self_test:
            from pilot.desktop_locale import language, translate

            messagebox.showerror(
                translate("无法打开程序", language()),
                translate("请检查安装位置和组件完整性，使用可信的完整安装包修复。", language()),
                parent=root,
            )
        raise


if __name__ == "__main__":
    main()

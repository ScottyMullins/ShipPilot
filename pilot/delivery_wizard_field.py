"""Site checks with separate evidence capture and review steps."""

from datetime import datetime
from pathlib import Path
from tkinter import filedialog, messagebox

from pilot import site_names
from pilot.delivery_wizard_paint import Course, Seal
from pilot.delivery_wizard_ui import AMBER, EDGE, INK, RED, SUB, TEAL, Shell

STATES = {
    "PENDING": ("未录入", SUB),
    "REVIEW": ("待复核", AMBER),
    "FAIL": ("未通过", RED),
    "PASS": ("已通过", TEAL),
    "REJECT": ("已退回", RED),
}


def stamp():
    return datetime.now().strftime("%Y%m%d-%H%M%S")


class FieldWindow(Shell):
    report: dict = {}
    field_home = None
    names: dict = {}
    station = ""

    def own(self, text, mark=False):
        """The text with the names people chose in place of the codes, or next to them."""
        names = self.names
        return (lambda tr: site_names.swap(names, tr(text), mark)) if names else text

    def signpost(self):
        """The warehouse at the head of the line."""
        self.caption(self.place, self.own("本机 · WH1"))

    def save_digest(self, value):
        box = self.panel("交接包的指纹")
        self.note(box, "请复制下来，和文件**分开保管**。对方要用它核对文件有没有被改过。", top=2)
        self.input(box, "hash", "SHA-256", value).configure(state="readonly")
        self.controls.pop()

    def verify_page(self):
        self.page(
            "verify",
            "文件有没有被改过？",
            "选择收到的**诊断包**或**验收包**，再填对方单独给你的 **SHA-256**。",
        )
        box = self.panel("两样东西要分开拿到")
        self.input(
            box,
            "file",
            "交接包",
            browse=lambda: filedialog.askopenfilename(
                parent=self.tk, title=self.tr("选择交接包"), filetypes=[("ZIP", "*.zip")]
            ),
        )
        self.input(box, "expect", "独立保管的 SHA-256")
        self.button(self.row(top=20), "开始核验", self.verify_package, "verify_run", type_="primary", big=True)
        self.outcome = self.row(top=20)

    def stamped(self, text, good, words):
        """The answer as a stamp, with one sentence next to it."""
        for old in self.outcome.winfo_children():
            old.destroy()
        Seal(self, self.outcome, text, good).pack(side="left", padx=(0, self.px(26)))
        self.note(self.row(self.outcome, top=26), words, INK, size=17)

    def verify_package(self):
        path = self.vars["file"].get().strip()
        expected = self.vars["expect"].get().strip()
        if not path or not expected:
            self.notice("请提供交接包及独立摘要。", True)
            return

        def check():
            try:
                return self.ops.verify(Path(path), expected), ""
            except ValueError as exc:
                return None, str(exc)

        def show(found):
            result, reason = found
            if not result:
                self.stamped("对不上", False, "**不要使用这份文件。**请向对方重新要一份，并再核对一次 SHA-256。")
                self.notice(reason, True)
                return
            if result["kind"] == "field":
                label = "模拟验收包" if result["simulated"] else "现场记录包"
                alert = not result["complete"]
                outcome = (
                    "验收未完成，需逐项复核"
                    if alert
                    else ("仅完成模拟演练" if result["simulated"] else "现场记录已复核，仍需独立签认")
                )
            else:
                label = "诊断包"
                alert = not result["ok"]
                outcome = "诊断有故障，请处理后复查" if alert else "未检出失败项，仍需逐项核对警告"
            self.stamped("一致", True, f"{label}**没有被改过**。{outcome}。")
            self.notice(f"{label}内容与摘要一致。{outcome}。未授权投产。", alert)

        self.run("正在核验交接包…", check, show)

    def field(self):
        if self.field_home:
            self.read_field(self.field_home)
            return
        self.page("field", "开工前逐项走一遍", "一共 **21 项**，一个人录入、**另一个人复核**。全部通过才能签认。")
        Course(self, self.body, self.course([])).pack(fill="x", pady=(self.px(24), 0))
        box = self.panel("新建一份记录", top=14)
        self.input(box, "site", "现场名称", self.names.get("WH1", "WH1"))
        self.choice(box, "mode", (("demo", "模拟演练"), ("site", "现场实测")), "demo")
        self.note(box, "没接真实设备就选**模拟演练**。两种记录**不能互转**，也不会自动开通生产。", top=12, size=14)
        self.button(
            self.row(box, top=16), "选择保存位置并创建", self.new_field, "new_field", type_="primary", big=True
        )
        box = self.panel("接着上次的做")
        self.note(box, "打开已有的记录目录，继续录入、复核或导出。", top=2)
        self.button(self.row(box, top=12), "打开已有目录", self.open_field, "open_field")

    def leave_field(self):
        self.field_home = None
        self.report = {}
        self.field()

    def open_field(self):
        folder = filedialog.askdirectory(parent=self.tk, title=self.tr("打开验收记录目录"), mustexist=True)
        if folder:
            self.read_field(Path(folder))

    def read_field(self, home):
        self.run(
            "正在核对验收记录…",
            lambda: self.ops.field_status(home),
            lambda result: self.field_list(result, home),
        )

    def new_field(self):
        demo = self.vars["mode"].get() == "demo"
        site = self.vars["site"].get().strip()
        if not site:
            self.notice("请输入现场名称。", True)
            return
        if not demo and not messagebox.askyesno(
            self.tr("确认现场实测"),
            self.tr("请确认本次使用真实设备与现场证据。模拟数据只能填入模拟演练记录。"),
            parent=self.tk,
            default="no",
        ):
            return
        folder = filedialog.askdirectory(
            parent=self.tk, title=self.tr("选择上级目录，将在其中新建验收文件夹"), mustexist=True
        )
        if not folder:
            return
        home = Path(folder) / self.tr(("演练-" if demo else "实测-") + stamp())
        self.run(
            "正在创建独立记录…",
            lambda: self.ops.field_init(home, simulated=demo, site=site),
            lambda result: self.field_list(result, home),
        )

    def course(self, items):
        """Two lines of stops: installing the program, then running it on site."""
        look = {"PASS": "PASS", "FAIL": "FAIL", "REJECT": "FAIL", "REVIEW": "WARN"}
        marks = {c["id"]: "FAIL" if c.get("intact") is False else look.get(c["status"], "") for c in items}
        return [
            ("安装与部署", [(k, marks.get(k, "")) for k in (f"DP{i:02}" for i in range(1, 7))]),
            ("现场运行", [(k, marks.get(k, "")) for k in (f"DR{i:02}" for i in range(1, 16))]),
        ]

    def field_name(self):
        return ("模拟演练" if self.report["simulated"] else "现场实测") + "   /   " + self.report["site"]

    def field_list(self, report, home=None):
        self.field_home = home or self.field_home
        self.report = report
        items = report["cases"]
        passed = sum(c["status"] == "PASS" and c.get("intact") is not False for c in items)
        waiting = sum(c["status"] == "REVIEW" for c in items)
        changed = any(c.get("intact") is False for c in items)
        self.mark("field", "FAIL" if changed else "PASS" if passed == len(items) else "WARN" if waiting else "")
        self.page(
            "field",
            f"{passed} / {len(items)} 项通过",
            f"待复核 **{waiting} 项**，还没录入 **{sum(c['status'] == 'PENDING' for c in items)} 项**。最后一项签认要等其他项都通过。",
            str(self.field_home),
            above=self.field_name(),
        )
        Course(self, self.body, self.course(items)).pack(fill="x", pady=(self.px(24), 0))
        if changed:
            self.tip("**原件缺失或已变化。**请核对下方标为「原件异常」的记录。", "bad")
        elif report["simulated"]:
            self.tip("这是**模拟演练**的记录，不能当作现场签认。")
        elif report["ready"]:
            self.tip("记录已经齐了。**现场签字**和**生产授权**请另外办理。", "good")
        else:
            self.tip("请保留**证据原件**和这个目录，逐项完成录入和复核。")
        if report.get("package_sha256"):
            self.save_digest(report["package_sha256"])
        actions = self.row(top=18)
        self.button(actions, "导出验收包", self.export_field, "export", type_="primary", big=True)
        self.button(actions, "刷新记录", self.field, "refresh", big=True)
        self.button(actions, "换一份记录", self.leave_field, "switch", big=True)
        box = self.panel(top=20)
        for item in items:
            line = self.row(box, top=3, bottom=3)
            name, color = ("原件异常", RED) if item.get("intact") is False else STATES[item["status"]]
            self.button(
                line,
                "查看",
                lambda current=item: self.item_page(current),
                item["id"],
                side="right",
                type_="link",
            )
            self.label(line, name, 14, color, True).pack(side="right", padx=self.px(8))
            self.label(line, item["id"], 15, SUB, True).pack(side="left", padx=(0, self.px(14)))
            self.wrap(self.label(line, item["title"], 15, INK, True)).pack(side="left", fill="x", expand=True)
            self.row(box, bg=EDGE).configure(height=1)

    def export_field(self):
        out = filedialog.asksaveasfilename(
            parent=self.tk,
            title=self.tr("保存至新 ZIP 文件"),
            filetypes=[("ZIP", "*.zip")],
            defaultextension=".zip",
            initialfile=self.tr(
                "演练记录-" + stamp() + ".zip" if self.report["simulated"] else "现场记录-" + stamp() + ".zip"
            ),
        )
        if not out:
            return

        def saved(report):
            self.field_list(report)
            self.notice("已保存至 " + out + "。原始证据请单独保管。")

        home = self.field_home
        self.run("正在复核并导出验收记录…", lambda: self.ops.export(home, Path(out)), saved)

    def item_page(self, item, mode="view"):
        status = item["status"]
        title, color = ("原件异常", RED) if item.get("intact") is False else STATES[status]
        self.page("field", item["title"], item["criterion"], str(self.field_home), above=item["id"] + " · " + self.field_name())
        line = self.row(top=14)
        self.button(line, "返回清单", self.field, "back")
        self.label(line, title, 16, color, True).pack(side="left", padx=self.px(8))
        if mode == "record":
            self.form(item)
            return
        if status != "PENDING":
            box = self.panel()
            self.note(
                box,
                ("记录结果　通过" if item["passed"] else "记录结果　未通过"),
                TEAL if item["passed"] else RED,
                bold=True,
                size=18,
                top=0,
            )
            for key, label in (
                ("operator", "经办人"),
                ("shift", "时间与班次"),
                ("device", "设备和版本"),
                ("target", "批准目标"),
                ("observation", "现场观测"),
                ("remedy", "异常处理"),
                ("evidence", "证据位置"),
                ("sha256", "SHA-256"),
                ("reviewer", "复核人"),
                ("note", "复核说明"),
            ):
                if item.get(key):
                    self.note(
                        box,
                        label + "　" + str(item[key]),
                        INK if key in ("note", "observation") else SUB,
                        top=7,
                    )
        if status == "REVIEW":
            self.review_form(item)
        block = item["id"] == "DR15" and any(
            i["id"] != "DR15" and (i["status"] != "PASS" or i.get("intact") is False)
            for i in self.report["cases"]
        )
        if block:
            self.tip("其他项目**还没有全部通过**，暂时不能录入最终签认。")
        else:
            self.button(
                self.row(top=16),
                "录入观测" if status == "PENDING" else "重新录入",
                lambda: self.item_page(item, "record"),
                "record",
                type_="primary" if status == "PENDING" else "plain",
                big=True,
            )

    def form(self, item):
        self.tip("只填这一项看到的情况。**不要写密码、面单原文或访问密钥**。")
        box = self.panel()
        for key, label in (
            ("operator", "经办人"),
            ("shift", "时间与班次"),
            ("device", "设备和版本"),
            ("target", "批准目标"),
            ("observation", "现场观测"),
        ):
            self.input(box, key, label)
        self.input(
            box,
            "evidence",
            "证据原件（仅登记摘要，请保留原件）",
            browse=lambda: filedialog.askopenfilename(parent=self.tk, title=self.tr("选择本地证据文件")),
        )
        self.choice(box, "passed", (("no", "未通过"), ("yes", "通过")), "no")
        self.input(box, "remedy", "异常处理（未通过时必填）")
        actions = self.row(top=12)
        self.button(actions, "提交复核", lambda: self.submit(item), "submit", type_="primary", big=True)
        self.button(actions, "取消", lambda: self.item_page(item), "cancel", big=True)

    def submit(self, item):
        values = {k: v.get().strip() for k, v in self.vars.items()}
        passed = values.pop("passed") == "yes"
        if any(not v for k, v in values.items() if k != "remedy" or not passed):
            self.notice("请补全观测与证据。未通过时还需记录异常处理。", True)
            return
        if item["status"] != "PENDING" and not messagebox.askyesno(
            self.tr("重新录入"), self.tr("本项将重新等待复核，既有结论保留在历史中。确认提交？"), parent=self.tk, default="no"
        ):
            return
        home = self.field_home
        self.run(
            "正在核对原件并写入观测…",
            lambda: self.ops.record(home, item["id"], expected=item, passed=passed, **values),
            self.field_list,
        )

    def review_form(self, item):
        self.tip("请由**另一个人**核对证据和结论。认可一条失败的记录，这一项**仍然是未通过**。")
        box = self.panel()
        self.input(box, "reviewer", "复核人")
        self.input(box, "note", "复核说明")
        self.choice(box, "approved", (("no", "退回重录"), ("yes", "认可本次结论")), "no")
        self.button(self.row(box, top=16), "确认复核", lambda: self.review(item), "review", type_="primary", big=True)

    def review(self, item):
        reviewer = self.vars["reviewer"].get().strip()
        note = self.vars["note"].get().strip()
        approved = self.vars["approved"].get() == "yes"
        if not reviewer or not note:
            self.notice("请填写复核人和复核说明。", True)
            return
        home = self.field_home
        self.run(
            "正在核验证据和复核身份…",
            lambda: self.ops.review(
                home, item["id"], expected=item, reviewer=reviewer, note=note, approved=approved
            ),
            self.field_list,
        )

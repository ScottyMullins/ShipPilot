using System;
using System.Drawing;
using System.IO;
using System.Reflection;
using System.Threading.Tasks;
using System.Windows.Forms;
using Microsoft.Web.WebView2.Core;
using Microsoft.Web.WebView2.WinForms;

[assembly: AssemblyTitle("ShipPilot Online")]
[assembly: AssemblyProduct("ShipPilot")]
[assembly: AssemblyVersion("2.4.0.0")]
[assembly: AssemblyInformationalVersion("2.4.0")]

internal sealed partial class Window : Form
{
    private readonly bool check;
    private bool chinese;
    private bool verified;
    private int issue;
    private WebView2 browser;
    private readonly Panel cover = new Panel { Dock = DockStyle.Fill };
    private readonly Panel card = new Panel { Width = 532, Height = 284, BackColor = Color.White };
    private readonly Label headline = new Label { AutoSize = false, Left = 30, Top = 74, Width = 478, Height = 42 };
    private readonly Label description = new Label { AutoSize = false, Left = 32, Top = 126, Width = 466, Height = 78 };
    private readonly Button language = new Button { Left = 398, Top = 21, Width = 102, Height = 36 };
    private readonly Button retry = new Button { Left = 32, Top = 216, Width = 164, Height = 40 };
    private readonly Timer timeout = new Timer { Interval = 35000 };
    private static readonly Color Teal = Color.FromArgb(13, 111, 95);
    private static readonly Color Ink = Color.FromArgb(24, 40, 63);
    private static readonly string Folder = Path.Combine(
        Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData), "ShipPilotOnline");
    private int result = 75;
    private int failures;
    private readonly Timer reconnect = new Timer();

    [STAThread]
    static int Main(string[] args)
    {
        bool check = args.Length == 1 && args[0] == "--check";
        if (args.Length != 0 && !check) return 64;
        Application.EnableVisualStyles();
        Application.SetCompatibleTextRenderingDefault(false);
        using (var app = new Window(check))
        {
            Application.Run(app);
            return app.result;
        }
    }

    private Window(bool test)
    {
        check = test;
        Text = "ShipPilot Online  ·  service.example.invalid";
        Icon = Icon.ExtractAssociatedIcon(Application.ExecutablePath);
        AutoScaleMode = AutoScaleMode.Dpi;
        AutoScaleDimensions = new SizeF(96, 96);
        Font = new Font("Segoe UI", 10);
        BackColor = Color.FromArgb(239, 244, 246);
        ForeColor = Ink;
        StartPosition = FormStartPosition.CenterScreen;
        MinimumSize = new Size(620, 470);
        Size = new Size(1360, 910);
        if (check) { ShowInTaskbar = false; Opacity = 0; }
        else WindowState = FormWindowState.Maximized;
        var brand = new Label { Left = 31, Top = 26, Width = 346, Height = 34, ForeColor = Teal,
                                Font = new Font(Font, FontStyle.Bold), Text = "ShipPilot    /    service.example.invalid" };
        headline.Font = new Font("Segoe UI", 17, FontStyle.Bold);
        description.ForeColor = Color.FromArgb(63, 80, 105);
        retry.BackColor = Teal;
        retry.ForeColor = Color.White;
        retry.FlatStyle = language.FlatStyle = FlatStyle.Flat;
        retry.FlatAppearance.BorderSize = 0;
        language.ForeColor = Teal;
        language.FlatAppearance.BorderColor = Color.FromArgb(196, 217, 212);
        language.Click += delegate { chinese = !chinese; Render(); };
        retry.Click += delegate { Connect(); };
        card.Controls.AddRange(new Control[] { brand, headline, description, language, retry });
        cover.Controls.Add(card);
        cover.Resize += delegate { CenterCard(); };
        Controls.Add(cover);
        reconnect.Tick += delegate {
            reconnect.Stop();
            if (issue == 71 && !Disposing && !IsDisposed) Connect();
        };
        FormClosed += delegate { reconnect.Stop(); reconnect.Dispose(); };
        timeout.Tick += delegate { Fail(71); };
        FormClosed += delegate { timeout.Stop(); timeout.Dispose(); };
        Shown += delegate { CenterCard(); Connect(); };
        Render();
    }

    private void CenterCard()
    {
        card.Left = Math.Max(0, (cover.Width - card.Width) / 2);
        card.Top = Math.Max(0, (cover.Height - card.Height) / 2);
    }

    private string L(string en, string zh) { return chinese ? zh : en; }

    private void Render()
    {
        language.Text = L("中文", "English");
        retry.Text = L("Try again", "重新连接");
        retry.Visible = issue != 0;
        AcceptButton = retry.Visible ? retry : null;
        switch (issue)
        {
            case 0:
                headline.Text = L("Connecting to your workspace", "正在连接工作台");
                description.Text = L("Checking the secure connection and sign-in service. Orders and evidence stay on the server.",
                                     "正在检查加密连接和登录服务。订单与证据统一保存在服务器。");
                break;
            case 70:
                headline.Text = L("WebView2 is unavailable", "WebView2 运行环境不可用");
                description.Text = L("Install or repair Microsoft Edge WebView2 Runtime, then try again. Check that your Windows account can write to Local App Data.",
                                     "请安装或修复 Microsoft Edge WebView2 运行时，检查本地应用目录写入权限后重试。");
                break;
            case 72:
                headline.Text = L("Certificate check failed", "证书验证失败");
                description.Text = L("Check the date and time on this PC. If the problem continues, ask your administrator to verify the site certificate.",
                                     "请检查本机日期和时间。若问题仍然存在，请联系管理员确认证书。");
                break;
            case 73:
                headline.Text = L("Sign-in service unavailable", "登录服务暂不可用");
                description.Text = L("This site did not return the expected secure sign-in page. Ask your administrator to check ShipPilot.",
                                     "服务器未返回预期的安全登录页面，请联系管理员检查 ShipPilot 服务。");
                break;
            case 74:
                headline.Text = L("The window stopped responding", "工作台窗口意外关闭");
                description.Text = L("Reconnect and check your last order before submitting it again. Unsaved changes may have been lost.",
                                     "请重新连接，先核对上一笔订单的保存结果。未保存的修改可能丢失。");
                break;
            default:
                headline.Text = L("Cannot reach the server", "暂时无法连接服务器");
                description.Text = L("Check the network connection and try again. ShipPilot will not open a local database or resubmit your work.",
                                     "请检查网络后重试。程序不会切换到本地数据库，也不会自动重交业务。");
                break;
        }
    }

    private void Fail(int code)
    {
        if (IsDisposed || Disposing || issue != 0) return;
        timeout.Stop();
        issue = result = code;
        if (check) { BeginInvoke((Action)Close); return; }
        if (browser != null) browser.Enabled = false;
        cover.Visible = true;
        cover.BringToFront();
        Render();
        retry.Focus();
        if (code == 71) {
            reconnect.Interval = Math.Min(60000, 2000 << Math.Min(failures, 5));
            failures = Math.Min(5, failures + 1);
            reconnect.Start();
        }
    }

    private bool Current(WebView2 owner)
    {
        return !IsDisposed && !Disposing && owner == browser && issue == 0 && !owner.IsDisposed;
    }

    // Only a separate, local UI test assembly implements this method. The release compiler elides it.
    partial void ConfigureFixture(CoreWebView2 core);
    partial void TestReload(CoreWebView2 core, ref bool pending);

    private async void Connect()
    {
        reconnect.Stop();
        var previous = browser;
        var view = new WebView2 { Dock = DockStyle.Fill, Enabled = false, TabStop = false };
        browser = view;
        if (previous != null) previous.Dispose();
        issue = 0;
        verified = false;
        Render();
        timeout.Start();
        try
        {
            view.CreationProperties = new CoreWebView2CreationProperties {
                UserDataFolder = Path.Combine(Folder, check ? "check" : "profile"),
                IsInPrivateModeEnabled = true,
                ProfileName = "Desk" + Guid.NewGuid().ToString("N")
            };
            Controls.Add(view);
            cover.BringToFront();
            await view.EnsureCoreWebView2Async(null);
            if (!Current(view)) return;
            var core = view.CoreWebView2;
            if (!core.Profile.IsInPrivateModeEnabled) { Fail(70); return; }
            core.Profile.IsPasswordAutosaveEnabled = false;
            core.Profile.IsGeneralAutofillEnabled = false;
            core.Settings.AreDevToolsEnabled = false;
            core.Settings.AreDefaultContextMenusEnabled = false;
            core.Settings.AreBrowserAcceleratorKeysEnabled = false;
            core.Settings.AreHostObjectsAllowed = false;
            core.Settings.IsWebMessageEnabled = false;
            core.Settings.IsStatusBarEnabled = false;
            core.Settings.IsBuiltInErrorPageEnabled = false;
            core.Settings.IsSwipeNavigationEnabled = false;
            core.NewWindowRequested += (s, e) => e.Handled = true;
            core.LaunchingExternalUriScheme += (s, e) => e.Cancel = true;
            core.PermissionRequested += (s, e) => e.State = CoreWebView2PermissionState.Deny;
            core.FrameNavigationStarting += (s, e) => e.Cancel = true;
            core.NavigationStarting += (s, e) => {
                if (!Current(view) || !Policy.Page(e.Uri)) e.Cancel = true;
            };
            core.AddWebResourceRequestedFilter("*", CoreWebView2WebResourceContext.All,
                                               CoreWebView2WebResourceRequestSourceKinds.All);
            core.WebResourceRequested += (s, e) => {
                if (!Policy.Resource(e.Request.Uri))
                    e.Response = core.Environment.CreateWebResourceResponse(null, 403, "Blocked", "");
            };
            core.ServerCertificateErrorDetected += (s, e) => {
                e.Action = CoreWebView2ServerCertificateErrorAction.Cancel;
                if (Current(view)) Fail(72);
            };
            core.ProcessFailed += (s, e) => {
                if (Current(view) && (e.ProcessFailedKind == CoreWebView2ProcessFailedKind.BrowserProcessExited ||
                                      e.ProcessFailedKind == CoreWebView2ProcessFailedKind.RenderProcessExited))
                    Fail(74);
            };
            core.WebResourceResponseReceived += async (s, e) => {
                if (!Current(view) || verified || e.Request.Uri != Policy.Home + "identity/status"
                    || e.Request.Method != "GET") return;
                try
                {
                    var response = e.Response;
                    var headers = response.Headers;
                    bool secured = response.StatusCode == 200
                        && headers.GetHeader("Content-Type").StartsWith("application/json", StringComparison.OrdinalIgnoreCase)
                        && headers.GetHeader("Strict-Transport-Security").Contains("max-age=")
                        && headers.GetHeader("Content-Security-Policy").Contains("frame-ancestors 'none'");
                    using (Stream body = await response.GetContentAsync())
                    using (var reader = new StreamReader(body))
                    {
                        var buffer = new char[65537];
                        int size = await reader.ReadBlockAsync(buffer, 0, buffer.Length);
                        if (!Current(view)) return;
                        if (!Policy.Ready(new string(buffer, 0, size), secured)) { Fail(73); return; }
                        verified = true;
                    }
                }
                catch (Exception) { if (Current(view)) Fail(73); }
            };
            core.NavigationCompleted += async (s, e) => {
                if (!Current(view)) return;
                if (!e.IsSuccess && e.WebErrorStatus == CoreWebView2WebErrorStatus.OperationCanceled) return;
                if (!e.IsSuccess || e.HttpStatusCode != 200) { Fail(71); return; }
                if (cover.Visible) await Reveal(view);
            };
            ConfigureFixture(core);
            if (chinese)
                await core.AddScriptToExecuteOnDocumentCreatedAsync(
                    "if(location.origin==='https://service.example.invalid')localStorage.setItem('shippilot.locale','zh-CN')");
            if (Current(view)) core.Navigate(Policy.Home);
        }
        catch (Exception) { if (Current(view)) Fail(70); }
    }

    private async Task Reveal(WebView2 view)
    {
        const string login = "document.querySelector('[data-testid=iam-username]')";
        const string pass = "document.querySelector('[data-testid=iam-password]')";
        try
        {
            var core = view.CoreWebView2;
            while (Current(view))
            {
                if (verified && Policy.Page(core.Source) &&
                    await core.ExecuteScriptAsync("!!(" + login + " && " + pass + ")") == "true")
                {
                    if (!Current(view)) return;
                    if (check)
                    {
                        // A read-only live check of the actual WebView. Never enter an account.
                        const string toggle = @"(() => {
                          const pick = x => document.querySelector('[data-testid=language] button[lang=' + x + ']');
                          if (!pick('zh-CN') || !pick('en') || document.documentElement.lang !== 'en') return false;
                          pick('zh-CN').click(); return true;
                        })()";
                        if (await core.ExecuteScriptAsync(toggle) != "true" ||
                            await core.ExecuteScriptAsync("document.documentElement.lang === 'zh-CN'") != "true")
                        { Fail(73); return; }
                    }
                    if (check)
                    {
                        bool pending = false;
                        TestReload(core, ref pending);
                        if (pending) return;
                    }
                    timeout.Stop();
                    failures = 0;
                    result = 0;
                    if (check) { Close(); return; }
                    view.Enabled = view.TabStop = true;
                    cover.Visible = false;
                    view.BringToFront();
                    view.Focus();
                    return;
                }
                await Task.Delay(125);
            }
        }
        catch (Exception) { if (Current(view)) Fail(73); }
    }
}

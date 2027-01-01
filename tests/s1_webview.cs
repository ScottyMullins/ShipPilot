// Standalone acceptance host. Never compiled into either shipped executable.
using System;
using System.IO;
using System.Threading.Tasks;
using System.Web.Script.Serialization;
using System.Windows.Forms;
using Microsoft.Web.WebView2.Core;
using Microsoft.Web.WebView2.WinForms;

internal sealed class InputFixture : Form
{
    readonly WebView2 view = new WebView2 { Dock = DockStyle.Fill };
    readonly JavaScriptSerializer json = new JavaScriptSerializer();
    int result = 1;
    string phase = "initialize";

    [STAThread]
    static int Main()
    {
        Application.EnableVisualStyles();
        using (var window = new InputFixture()) {
            Application.Run(window);
            return window.result;
        }
    }

    InputFixture()
    {
        Opacity = 0;
        ShowInTaskbar = false;
        Width = 1360;
        Height = 900;
        Controls.Add(view);
        Shown += Run;
    }

    async Task Expect(string label, string predicate)
    {
        phase = label;
        for (int i = 0; i < 150; i++) {
            if (await view.CoreWebView2.ExecuteScriptAsync("!!(" + predicate + ")") == "true") return;
            await Task.Delay(100);
        }
        throw new InvalidOperationException();
    }

    async Task Act(string statement)
    {
        if (await view.CoreWebView2.ExecuteScriptAsync("(()=>{" + statement + ";return true})()") != "true")
            throw new InvalidOperationException();
    }

    async Task TypeWord(string[] steps, string word)
    {
        foreach (var value in steps) {
            await view.CoreWebView2.CallDevToolsProtocolMethodAsync("Input.imeSetComposition",
                json.Serialize(new {text=value, selectionStart=value.Length, selectionEnd=value.Length}));
            await Expect("composing", "pick('proof-submit').disabled && document.activeElement===original");
        }
        await view.CoreWebView2.CallDevToolsProtocolMethodAsync("Input.insertText", json.Serialize(new {text=word}));
    }

    async Task OpenCase()
    {
        await Expect("order search", "pick('trade-q') && !pick('trade-find').disabled");
        await Act("fill('trade-q','MA-00000001');pick('trade-find').click()");
        await Expect("order details", "pick('order-evidence') && !pick('order-evidence').disabled");
        await Act("pick('order-evidence').click()");
        await Expect("note", "pick('proof-note') && !pick('proof-note').disabled");
    }

    async void Run(object sender, EventArgs args)
    {
        try {
            Uri origin = new Uri(Environment.GetEnvironmentVariable("TRADE_URL"));
            if (origin.Host != "127.0.0.1" || origin.Scheme != "http" || origin.AbsolutePath != "/") return;
            string target = new Uri(origin, "/?desk=service&panel=orders").AbsoluteUri;
            var options = new CoreWebView2EnvironmentOptions("--disable-background-networking --no-first-run");
            var environment = await CoreWebView2Environment.CreateAsync(null,
                Path.Combine(AppDomain.CurrentDomain.BaseDirectory, "profile"), options);
            await view.EnsureCoreWebView2Async(environment);
            var core = view.CoreWebView2;
            core.AddWebResourceRequestedFilter("*", CoreWebView2WebResourceContext.All);
            bool outside = false;
            core.WebResourceRequested += (s,e) => {
                if (!e.Request.Uri.StartsWith(origin.AbsoluteUri, StringComparison.Ordinal)) {
                    outside = true;
                    e.Response = environment.CreateWebResourceResponse(new MemoryStream(),403,"Denied","");
                }
            };
            await core.AddScriptToExecuteOnDocumentCreatedAsync(
                "window.pick=n=>document.querySelector('[data-testid='+n+']');" +
                "window.fill=(n,v)=>{pick(n).value=v;pick(n).dispatchEvent(new Event('input',{bubbles:true}))}");
            core.Navigate(target);
            await Expect("login", "pick('iam-username')");
            await Act("fill('iam-username','tradeservice');fill('iam-password'," +
                json.Serialize(Environment.GetEnvironmentVariable("FIXTURE_PASS")) + ");pick('iam-submit').click()");
            await OpenCase();
            await Act("window.original=pick('proof-note');original.focus();fill('proof-note','Review ')");
            await TypeWord(new string[]{"n","ni","nihao"}, "你好");
            await TypeWord(new string[]{"ni","nihon"}, "日本");
            await TypeWord(new string[]{"ㅎ","한","한그"}, "한글");
            await core.CallDevToolsProtocolMethodAsync("Input.insertText",json.Serialize(new {text=" café"}));
            await Expect("final text", "original.value==='Review 你好日本한글 café' && !pick('proof-submit').disabled");
            await Act("pick('proof-submit').click();pick('proof-submit').click()");
            await Expect("saved", "pick('proof-ok') && pick('proof-note').value===''");
            await Act("window.leaving=true");
            core.Navigate(target);
            await Expect("reopened", "window.pick && !window.leaving && pick('trade-q')");
            await OpenCase();
            await Expect("saved text", "pick('dossier').textContent.includes('Review 你好日本한글 café')");
            if (outside) throw new InvalidOperationException();
            result=0;
        } catch (Exception error) {
            Console.Error.WriteLine("Fixture failed at {0} ({1})",phase,error.GetType().Name);
        } finally { Close(); }
    }
}

// Compiled only into a disposable fixture. Every WebView2 resource comes from this handler.
using System;
using System.IO;
using System.Text;
using System.Text.RegularExpressions;
using Microsoft.Web.WebView2.Core;

internal sealed partial class Window
{
    private bool reload;
    partial void TestReload(CoreWebView2 core, ref bool pending)
    {
        if (Environment.GetEnvironmentVariable("SP_TEST_CASE") != "reload") return;
        pending = reload = true;
        cover.Visible = false;
        core.Reload();
    }

    partial void ConfigureFixture(CoreWebView2 core)
    {
        var scenario = Environment.GetEnvironmentVariable("SP_TEST_CASE");
        var root = Path.Combine(AppDomain.CurrentDomain.BaseDirectory, "public");
        core.WebResourceRequested += (s, e) => {
            string request = e.Request.Uri;
            string mime = "text/plain";
            int code = 200;
            byte[] bytes = new byte[0];
            if (request == Policy.Home)
            {
                mime = "text/html";
                if (scenario == "unavailable" || reload) code = 503;
                else bytes = File.ReadAllBytes(Path.Combine(root, "index.html"));
            }
            else if (request == Policy.Home + "identity/status")
            {
                mime = "application/json";
                string json = "{\"secure\":true,\"setup\":false,\"user\":null,\"hosted\":true}";
                switch (scenario)
                {
                    case "legacy": json = json.Replace(",\"hosted\":true", ""); break;
                    case "local": json = json.Replace("\"hosted\":true", "\"hosted\":false"); break;
                    case "setup": json = json.Replace("\"setup\":false", "\"setup\":true"); break;
                    case "invalid": json = "<h1>Wrong service</h1>"; break;
                }
                bytes = Encoding.UTF8.GetBytes(json);
            }
            else if (request.StartsWith(Policy.Home + "assets/", StringComparison.Ordinal) &&
                     Regex.IsMatch(request.Substring(Policy.Home.Length), @"^assets/[a-zA-Z0-9_.-]+\.(css|js)$"))
            {
                string path = Path.Combine(root, "assets", Path.GetFileName(request));
                mime = path.EndsWith(".js") ? "text/javascript" : "text/css";
                bytes = File.ReadAllBytes(path);
            }
            else code = 404;
            string headers = "Content-Type: " + mime + "; charset=utf-8\r\nCache-Control: no-store\r\n";
            if (scenario != "no-policy")
                headers += "Content-Security-Policy: default-src 'self'; style-src 'self' 'unsafe-inline'; frame-ancestors 'none'\r\n" +
                           "Strict-Transport-Security: max-age=15552000\r\n";
            e.Response = core.Environment.CreateWebResourceResponse(
                new MemoryStream(bytes), code, code == 200 ? "OK" : "Not available", headers);
        };
    }
}

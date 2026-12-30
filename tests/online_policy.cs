using System;
using System.Collections.Generic;

class OnlinePolicyTest
{
    static int checks;
    static void Require(bool result)
    {
        checks++;
        if (!result) throw new Exception("Online client policy failed at case " + checks);
    }

    static void Main()
    {
        const string site = "https://api.hazelsight.work/";
        Require(Policy.Home == site);
        Require(Policy.Page(site));
        Require(Policy.Page(site + "?desk=risk&panel=orders"));
        Require(Policy.Page("https://API.HAZELSIGHT.WORK:443/"));
        Require(!Policy.Page(site + "lab/state"));
        Require(Policy.Resource(site + "dossier/file?oid=1"));
        Require(Policy.Resource("blob:" + site + "example"));
        foreach (string value in new [] {
            null, "", "http://api.hazelsight.work/", "https://api.hazelsight.work.invalid/",
            "https://127.0.0.1/", "https://api.hazelsight.work:444/", "https://hazelsight.work/",
            "https://username@api.hazelsight.work/", "https://api.hazelsight.work@invalid.example/",
            "https://api.hazelsight.work./", "file:///C:/Work/", "javascript:void(0)",
            "data:text/html,example", "ms-settings:display", "blob:https://other.example/file",
            "https://api.hazelsight.work\\@invalid.example", "https://api.hazelsight.work%2Einvalid/"
        }) Require(!Policy.Page(value) && !Policy.Resource(value));
        const string signIn = "{\"secure\":true,\"setup\":false,\"user\":null";
        Require(Policy.Ready(signIn + ",\"hosted\":true}", true)); // New server
        Require(Policy.Ready(signIn + "}", true)); // Secured 1.9.0 site
        Require(!Policy.Ready(signIn + "}", false));
        Require(!Policy.Ready(signIn + ",\"hosted\":false}", true));
        Require(!Policy.Ready(signIn + ",\"hosted\":null}", true));
        Require(!Policy.Ready(signIn + ",\"hosted\":\"true\"}", true));
        Require(!Policy.Ready("{\"secure\":false,\"setup\":false,\"user\":null}", true));
        Require(!Policy.Ready("{\"secure\":true,\"setup\":true,\"user\":null}", true));
        Require(!Policy.Ready("{\"setup\":false}", true));
        Require(!Policy.Ready(signIn.Replace("null", "{}") + "}", true));
        Require(!Policy.Ready("[]", true));
        Require(!Policy.Ready("<h1>Domain pending</h1>", true));
        Require(!Policy.Ready("", true));
        Require(!Policy.Ready(null, true));
        Require(!Policy.Ready(new String('x', 66000), true));
        Console.WriteLine("PASS " + checks + " online client policy checks");
    }
}

using System;
using System.Collections.Generic;
using System.Web.Script.Serialization;

internal static class Policy
{
    internal const string Home = "https://service.example.invalid/";
    private static readonly Uri Origin = new Uri(Home);

    private static bool Site(string value, out Uri uri)
    {
        return Uri.TryCreate(value, UriKind.Absolute, out uri)
            && !value.Contains("\\") && uri.Scheme == Uri.UriSchemeHttps
            && uri.Port == Origin.Port && uri.UserInfo.Length == 0
            && String.Equals(uri.IdnHost, Origin.IdnHost, StringComparison.OrdinalIgnoreCase);
    }

    internal static bool Page(string value)
    {
        Uri uri;
        return Site(value, out uri) && uri.AbsolutePath == "/";
    }

    internal static bool Resource(string value)
    {
        Uri uri;
        return Site(value, out uri) ||
            (value != null && value.StartsWith("blob:", StringComparison.Ordinal) && Site(value.Substring(5), out uri));
    }

    internal static bool Ready(string json, bool secureHeaders)
    {
        if (!secureHeaders || String.IsNullOrEmpty(json) || json.Length > 65536) return false;
        try
        {
            var parser = new JavaScriptSerializer { MaxJsonLength = 65536, RecursionLimit = 16 };
            var data = parser.DeserializeObject(json) as Dictionary<string,object>;
            object secure, setup, hosted, user;
            // Older hosted builds predate the flag. Explicit false always denies access.
            return data != null && data.TryGetValue("user", out user) && user == null
                && data.TryGetValue("secure", out secure) && true.Equals(secure)
                && data.TryGetValue("setup", out setup) && false.Equals(setup)
                && (!data.TryGetValue("hosted", out hosted) || true.Equals(hosted));
        }
        catch (ArgumentException) { return false; }
        catch (InvalidOperationException) { return false; }
    }
}

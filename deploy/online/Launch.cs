using System;
using System.Collections.Generic;
using System.Diagnostics;
using System.IO;
using System.Linq;
using System.Reflection;
using System.Security.Cryptography;
using System.Windows.Forms;

[assembly: AssemblyTitle("ShipPilot Online")]
[assembly: AssemblyProduct("ShipPilot")]
[assembly: AssemblyDescription("Online workstation for Windows x64")]
[assembly: AssemblyVersion("2.0.0.1")]
[assembly: AssemblyInformationalVersion("2.0.0-online.1")]

internal static class Launch
{
    const string Host = "ShipPilot.Workstation.exe";
    static readonly string[] Parts = {
        Host, "Microsoft.Web.WebView2.Core.dll", "Microsoft.Web.WebView2.WinForms.dll",
        "WebView2Loader.dll", "WebView2.txt"
    };

    static byte[] Resource(string name)
    {
        using (Stream stream = Assembly.GetExecutingAssembly().GetManifestResourceStream(name))
        using (var output = new MemoryStream())
        {
            stream.CopyTo(output);
            return output.ToArray();
        }
    }

    // Move into place only after the full file is written. Never search PATH for a host or loader.
    static FileStream Pin(string dir, string name, byte[] expected)
    {
        string target = Path.Combine(dir, name);
        if (!File.Exists(target))
        {
            string temp = Path.Combine(dir, Guid.NewGuid().ToString("N") + ".tmp");
            try
            {
                using (var dst = new FileStream(temp, FileMode.CreateNew, FileAccess.Write, FileShare.None))
                    dst.Write(expected, 0, expected.Length);
                try { File.Move(temp, target); }
                catch (IOException) { if (!File.Exists(target)) throw; }
            }
            finally { if (File.Exists(temp)) File.Delete(temp); }
        }
        if ((File.GetAttributes(target) & FileAttributes.ReparsePoint) != 0)
            throw new InvalidDataException();
        var handle = new FileStream(target, FileMode.Open, FileAccess.Read, FileShare.Read);
        try
        {
            using (var input = new BinaryReader(handle, System.Text.Encoding.UTF8, true))
                if (handle.Length != expected.Length || !expected.SequenceEqual(input.ReadBytes(expected.Length)))
                    throw new InvalidDataException();
            return handle;
        }
        catch { handle.Dispose(); throw; }
    }

    [STAThread]
    static int Main(string[] args)
    {
        bool test = args.Length == 1 && args[0] == "--check";
        if (args.Length != 0 && !test) return 64;
        var handles = new List<FileStream>();
        try
        {
            string folder;
            using (var sha = SHA256.Create())
            using (var file = File.OpenRead(Assembly.GetExecutingAssembly().Location))
                folder = BitConverter.ToString(sha.ComputeHash(file)).Replace("-", "").Substring(0, 24);
            string root = Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData),
                                       "ShipPilotOnline", "runtime", folder);
            Directory.CreateDirectory(root);
            foreach (string name in Parts) handles.Add(Pin(root, name, Resource(name)));
            var start = new ProcessStartInfo(Path.Combine(root, Host), test ? "--check" : "") {
                WorkingDirectory = root, UseShellExecute = false, CreateNoWindow = test
            };
            // Do not inherit debug ports, alternate browser binaries or certificate bypass flags.
            foreach (string name in start.EnvironmentVariables.Keys.Cast<string>().ToArray())
                if (name.StartsWith("WEBVIEW2_", StringComparison.OrdinalIgnoreCase))
                    start.EnvironmentVariables.Remove(name);
            using (Process app = Process.Start(start))
            {
                app.WaitForExit();
                return app.ExitCode;
            }
        }
        catch (Exception)
        {
            if (!test)
                MessageBox.Show("ShipPilot could not verify its local components. Check free space and write access to Local App Data. If this continues, ask your administrator to restore the client.\n\n无法校验本机组件。请检查磁盘空间和本地应用目录的写入权限，或联系管理员恢复客户端。",
                                "ShipPilot Online", MessageBoxButtons.OK, MessageBoxIcon.Error);
            return 65;
        }
        finally { foreach (var handle in handles) handle.Dispose(); }
    }
}

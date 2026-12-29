// Native Windows entry for the WH1 offline trial. No elevation or online bootstrap.
using System;
using System.Diagnostics;
using System.Collections.Generic;
using System.ComponentModel;
using System.IO;
using System.IO.Compression;
using System.Linq;
using System.Reflection;
using System.Security.Cryptography;
using System.Text;
using System.Text.RegularExpressions;
using System.Windows.Forms;
using System.Web.Script.Serialization;
using System.Drawing;
using System.Drawing.Drawing2D;

static class Package {
    const string Settings = @"HKEY_CURRENT_USER\Software\ShipPilot";
    static bool Chinese;
    static bool ReadLanguage() {
        try { return "zh-CN".Equals(Microsoft.Win32.Registry.GetValue(Settings,"Language","en")); }
        catch (Exception) { return false; }
    }
    static string TextFor(string english,string chinese) { return Chinese ? chinese : english; }
    static string root;
    static string code = "START";
#if SETUP
    static Label headline = null;
    static Track track = null;
#endif
    static void Note(string id,string message,int percent) {
        code = id;
#if SETUP
        if(headline!=null) headline.Invoke((Action)delegate{
            headline.Text=message;
            track.Percent=percent;
        });
#endif
    }
    static void Check(bool ok,string why) {
        if(!ok) throw new InvalidDataException(why);
    }
    static string Clean(string path) {
        Check(Path.IsPathRooted(path) && Regex.IsMatch(path,@"^[a-zA-Z]:\\") && Path.GetFullPath(path)==path &&
            path.Length>3 && path.Length<259 && !path.Substring(3).Contains(":") &&
            !path.Split('\\').Any(x=>x.EndsWith(" ")||x.EndsWith(".")), TextFor("Choose a shorter absolute path on a local drive.","路径无效，请使用较短的本地绝对路径。"));
        for(string p=path; p!=null; p=Path.GetDirectoryName(p)) {
            if(File.Exists(p)||Directory.Exists(p))
                Check((File.GetAttributes(p)&FileAttributes.ReparsePoint)==0,TextFor("Linked directories are not supported.","不支持目录链接。"));
        }
        return path;
    }
    static string VersionName(string s) {
        Check(Regex.IsMatch(s,@"\A(0|[1-9][0-9]{0,3})(\.(0|[1-9][0-9]{0,3})){2}\z"),TextFor("Invalid version number.","版本编号无效。"));
        return s;
    }
    static string Slot(string version) {
        return Clean(Path.Combine(root,"releases",VersionName(version)));
    }
    static Stream Resource(string name) {
        return Assembly.GetExecutingAssembly().GetManifestResourceStream(name);
    }
    static byte[] Bytes(string name) {
        using(var s=Resource(name)) using(var m=new MemoryStream()) {s.CopyTo(m);return m.ToArray();}
    }
    static string Hash(Stream f) {
        using(var alg=SHA256.Create()) return BitConverter.ToString(alg.ComputeHash(f)).Replace("-","").ToLowerInvariant();
    }
    static void Authenticate(byte[] listing,byte[] signature) {
        using(var rsa=new RSACryptoServiceProvider()) {
            rsa.PersistKeyInCsp=false;
            rsa.ImportCspBlob(Bytes("trust"));
            Check(rsa.VerifyData(listing,"SHA256",signature),TextFor("The manifest signature is invalid.","清单签名未通过。"));
        }
    }
    static Dictionary<string,string> Manifest(string version,byte[] listing,byte[] signature) {
        Authenticate(listing,signature);
        var rows=new UTF8Encoding(false,true).GetString(listing).TrimEnd('\n').Split('\n');
        Check(rows[0]==version+" WH1-queue-1",TextFor("The version or queue format does not match.","版本或队列格式不匹配。"));
        var items=new Dictionary<string,string>(StringComparer.OrdinalIgnoreCase);
        foreach(string row in rows.Skip(1)) {
            string name=row.Substring(65);
            Check(row[64]==' ' && !name.Contains("\\") && !name.Contains(":") &&
                 name.Split('/').All(x=>x.Length>0 && !x.EndsWith(".") && !x.EndsWith(" ")),TextFor("Invalid manifest path.","清单路径无效。"));
            items.Add(name.Replace('/','\\'),row.Substring(0,64));
        }
        Check(items.ContainsKey("runtime\\python.exe") && items.ContainsKey("pilot\\delivery_install.py"),TextFor("A required file is missing.","缺少必需文件。"));
        return items;
    }
    static void Inspect(string dir,string prefix,Dictionary<string,string> items) {
        foreach(var file in Directory.EnumerateFileSystemEntries(dir)) {
            var attr=File.GetAttributes(file);
            Check((attr&FileAttributes.ReparsePoint)==0,TextFor("The program folder contains links.","程序目录包含链接。"));
            string relative=prefix+Path.GetFileName(file);
            if((attr&FileAttributes.Directory)!=0) {
                Inspect(file,relative+"\\",items);
            } else if(relative!="release.lst" && relative!="release.sig") {
                string hash;
                Check(items.TryGetValue(relative,out hash),TextFor("Unexpected files were found.","存在清单外文件。"));
                using(var f=File.OpenRead(file)) Check(Hash(f)==hash,TextFor("File verification failed.","文件校验失败。"));
                items.Remove(relative);
            }
        }
    }
    static void Verify(string version) {
        string folder=Slot(version);
        byte[] list=File.ReadAllBytes(Clean(Path.Combine(folder,"release.lst")));
        byte[] sig=File.ReadAllBytes(Clean(Path.Combine(folder,"release.sig")));
        var items=Manifest(version,list,sig);
        Inspect(folder,"",items);
        Check(items.Count==0,TextFor("Application files are incomplete.","程序文件不完整。"));
    }
    static int Run(string folder,string command,bool wizard) {
        var psi=new ProcessStartInfo(Path.Combine(folder,wizard?@"runtime\pythonw.exe":@"runtime\python.exe"),
            "-E -s -B -X utf8 -m "+command);
        psi.UseShellExecute=false;
        psi.WorkingDirectory=folder;
        psi.CreateNoWindow=true;
        foreach(var name in psi.EnvironmentVariables.Keys.Cast<string>().ToList()) {
            if(Regex.IsMatch(name,@"^(P1_|P2_|SHIP_|CELERY_|PYTHON|TCL_|TK_|PG|NODE_)",RegexOptions.IgnoreCase))
                psi.EnvironmentVariables.Remove(name);
        }
        psi.EnvironmentVariables["PATH"]=Path.Combine(folder,"runtime")+";"+Environment.SystemDirectory+";"+Environment.GetFolderPath(Environment.SpecialFolder.Windows);
        psi.RedirectStandardError=!wizard;
        psi.StandardErrorEncoding=wizard?null:Encoding.UTF8;
        using(var p=Process.Start(psi)) {
            if(wizard) return 0;
            var err=p.StandardError.ReadToEndAsync();
            if(!p.WaitForExit(900000)) { p.Kill(); throw new InvalidDataException(TextFor("The self-test timed out.","自检超时。")); }
            if(Chinese && p.ExitCode!=0 && err.Result.Trim().EndsWith("。") && err.Result.Length<150)
                throw new InvalidDataException(err.Result.Trim());
            return p.ExitCode;
        }
    }
#if SETUP
    static int Install() {
        Note("PLATFORM",TextFor("Checking Windows and the installation folder","正在检查 Windows 和安装位置"),6);
        Check(Environment.Is64BitOperatingSystem && Environment.OSVersion.Platform==PlatformID.Win32NT && Environment.OSVersion.Version.Build>=17763,TextFor("Requires 64-bit Windows 10 version 1809 or later.","需要 Windows x64 版本 1809 或更新版本。"));
        string app=Path.Combine(root,"ShipPilot.exe");
        if(Directory.Exists(root)) {
            Check(!Directory.EnumerateFileSystemEntries(root).Any() || (File.Exists(Clean(app)) && Directory.Exists(Clean(Path.Combine(root,"releases")))),TextFor("The folder contains unrelated files. Choose a different location.","目录已有其他文件，请勿覆盖。"));
        }
        string user=Environment.GetEnvironmentVariable("LOCALAPPDATA");
        foreach(string folder in new[]{"ShipPilot","ShipPilotDeploy"}) {
            string dest=Path.Combine(user,folder)+"\\";
            Check(!(root+"\\").StartsWith(dest,StringComparison.OrdinalIgnoreCase) && !dest.StartsWith(root+"\\",StringComparison.OrdinalIgnoreCase),TextFor("Keep application files separate from data.","请把程序和数据分开。"));
        }
        Note("SIGNATURE",TextFor("Verifying the release manifest and signature","正在核验离线发行清单与签名"),12);
        var list=Bytes("listing");
        var sig=Bytes("signature");
        string version=VersionName(Encoding.UTF8.GetString(list).Split(' ')[0]);
        var items=Manifest(version,list,sig);
        string destSlot=Slot(version);
        string directory=Path.GetDirectoryName(destSlot);
        string temp=Path.Combine(directory,"w"+Guid.NewGuid().ToString("N").Substring(0,8));
        using(var zip=new ZipArchive(Resource("payload"),ZipArchiveMode.Read,false,Encoding.UTF8)) {
            long needed=Directory.Exists(destSlot)?0:zip.Entries.Sum(x=>x.Length);
            Check(new DriveInfo(Path.GetPathRoot(root)).AvailableFreeSpace>needed+2147483648L,TextFor("Insufficient disk space. Leave 2 GiB free for the application and data.","空间不足，请为运行和数据预留 2 GiB。"));
            Check(items.Count==zip.Entries.Count && items.Keys.All(n=>temp.Length+n.Length+1<259),TextFor("Check the file count and installation path length.","文件数量异常或安装路径过长。"));
            Directory.CreateDirectory(directory);
            using(var gate=File.Open(Clean(Path.Combine(root,"setup.lock")),FileMode.OpenOrCreate,FileAccess.ReadWrite,FileShare.None)) {
                if(!File.Exists(app)) {
                    string exe=app+"."+Guid.NewGuid().ToString("N")+".tmp";
                    File.WriteAllBytes(exe,Bytes("runner"));
                    File.WriteAllBytes(app+".sig",Bytes("runnerSig"));
                    File.Move(exe,app);
                }
                Authenticate(File.ReadAllBytes(Clean(app)),File.ReadAllBytes(Clean(app+".sig")));
                if(!Directory.Exists(destSlot)) {
                    Note("UNPACK",TextFor("Extracting the runtime, database and workbench","正在展开离线运行时、数据库和工作台"),18);
                    Directory.CreateDirectory(temp);
                    int n=0;
                    foreach(var entry in zip.Entries) {
                        string key=entry.FullName.Replace('/','\\');
                        Check(items.Remove(key),TextFor("Unexpected package contents.","离线包文件不匹配。"));
                        string path=Path.Combine(temp,key);
                        Directory.CreateDirectory(Path.GetDirectoryName(path));
                        using(var input=entry.Open()) using(var output=File.Open(path,FileMode.CreateNew))
                            input.CopyTo(output);
                        if(++n%300==0) Note("UNPACK",TextFor("Extracting components   ","正在展开离线组件   ")+n+" / "+zip.Entries.Count,18+50*n/zip.Entries.Count);
                    }
                    File.WriteAllBytes(Path.Combine(temp,"release.lst"),list);
                    File.WriteAllBytes(Path.Combine(temp,"release.sig"),sig);
                    var hashes=Manifest(version,list,sig);
                    Note("READBACK",TextFor("Verifying installed files","正在逐项核对已写入的文件"),72);
                    Inspect(temp,"",hashes);
                    Check(hashes.Count==0,TextFor("Application files are missing.","缺少程序文件。"));
                    Directory.Move(temp,destSlot);
                } else {
                    Verify(version);
                    Check(File.ReadAllBytes(Path.Combine(destSlot,"release.lst")).SequenceEqual(list),TextFor("This version already exists with different contents.","同一版本的内容发生变更。"));
                }
                Note("ACTIVATE",TextFor("Checking queues, taking a snapshot and testing startup","正在检查队列、创建快照并试启动工作台"),84);
                Check(Run(destSlot,"pilot.delivery_install install",false)==0,TextFor("Activation failed. Check the data and runtime.","版本未激活，请检查数据和运行环境。"));
            }
        }
        Note("OK",TextFor("Installation complete","安装已完成"),100);
        return 0;
    }
#endif
    static int Execute(string[] args) {
#if SETUP
        return Install();
#else
        if(args.Length==2 && args[0]=="--verify") { Verify(args[1]);return 0; }
        var row=new JavaScriptSerializer().Deserialize<Dictionary<string,string>>(File.ReadAllText(Clean(Path.Combine(root,"channel.json"))));
        var version=VersionName(row["current"]);
        Verify(version);
        string slot=Slot(version);
        if(args.Length==0) return Run(slot,"pilot.delivery_wizard",true);
        Check(args.Length==1,TextFor("Invalid arguments.","参数错误。"));
        switch(args[0]) {
          case "--verify": return 0;
          case "--self-test": return Run(slot,"pilot.delivery_wizard --self-test",false);
          case "--smoke": return Run(slot,"pilot --smoke",false);
          case "--rollback": return Run(slot,"pilot.delivery_install rollback",false);
          default: throw new InvalidDataException(TextFor("Unsupported command.","不支持该命令。"));
        }
#endif
    }
    static string Error(Exception e) {
        return code+" · "+(e is InvalidDataException?e.Message:TextFor("Check permissions, free space and file integrity. Close other installers.","请检查目录权限、磁盘余量和文件完整性，确认没有其他安装任务。"));
    }
    [STAThread]
    static int Main(string[] args) {
        Chinese=ReadLanguage();
        bool quiet=args.Length>0;
        try {
#if SETUP
            Check(args.Length==0 || (args[0]=="--silent" && (args.Length==1 || (args.Length==3 && args[1]=="--root"))),TextFor("Invalid arguments.","参数无效。"));
            root=Clean(args.Length==3?args[2]:Path.Combine(Environment.GetEnvironmentVariable("LOCALAPPDATA"),"ShipPilotApp"));
            if(!quiet) return Interactive();
#else
            root=Clean(AppDomain.CurrentDomain.BaseDirectory.TrimEnd('\\'));
#endif
            return Execute(args);
        } catch(Exception e) {
            if(!quiet) MessageBox.Show(Error(e),TextFor("ShipPilot · Action failed","发货留证 · 未完成"),MessageBoxButtons.OK,MessageBoxIcon.Error);
            else Console.Error.WriteLine(Error(e));
            return 2;
        }
    }
#if SETUP
    // The same colours as the program and the workbench: ink, the green line, amber for "mind this".
    static readonly Color Ink=Color.FromArgb(23,38,60), Quiet=Color.FromArgb(84,99,122), Paper=Color.FromArgb(251,252,253),
        Green=Color.FromArgb(15,122,108), Deep=Color.FromArgb(10,95,84), Mint=Color.FromArgb(231,243,240),
        Pale=Color.FromArgb(195,204,216), Amber=Color.FromArgb(224,138,30), Red=Color.FromArgb(172,53,42);

    static GraphicsPath Round(RectangleF box,float radius) {
        float d=Math.Max(1,Math.Min(radius*2,Math.Min(box.Width,box.Height)));
        var path=new GraphicsPath();
        path.AddArc(box.Left,box.Top,d,d,180,90);
        path.AddArc(box.Right-d,box.Top,d,d,270,90);
        path.AddArc(box.Right-d,box.Bottom-d,d,d,0,90);
        path.AddArc(box.Left,box.Bottom-d,d,d,90,90);
        path.CloseFigure();
        return path;
    }
    sealed class Pill : Button {
        readonly bool main;
        bool over;
        public bool Chosen;
        public Pill(bool main) {
            this.main=main;
            SetStyle(ControlStyles.UserPaint|ControlStyles.AllPaintingInWmPaint|ControlStyles.OptimizedDoubleBuffer,true);
            FlatStyle=FlatStyle.Flat;
            Cursor=Cursors.Hand;
        }
        protected override void OnMouseEnter(EventArgs e) { over=true;Invalidate();base.OnMouseEnter(e); }
        protected override void OnMouseLeave(EventArgs e) { over=false;Invalidate();base.OnMouseLeave(e); }
        protected override void OnGotFocus(EventArgs e) { Invalidate();base.OnGotFocus(e); }
        protected override void OnLostFocus(EventArgs e) { Invalidate();base.OnLostFocus(e); }
        protected override void OnPaint(PaintEventArgs e) {
            var g=e.Graphics;
            float unit=g.DpiX/96f;
            g.Clear(Parent.BackColor);
            g.SmoothingMode=SmoothingMode.AntiAlias;
            var box=new RectangleF(2*unit,2*unit,Width-4*unit-1,Height-4*unit-1);
            Color fill=!Enabled?Color.FromArgb(230,235,241):main?(over?Deep:Green):Chosen||over?Mint:Color.White;
            using(var path=Round(box,Height)) using(var brush=new SolidBrush(fill)) {
                g.FillPath(brush,path);
                if(!main&&Enabled) using(var pen=new Pen(Chosen||over?Green:Pale,(Chosen?2:1)*unit)) g.DrawPath(pen,path);
                if(Focused&&Enabled) using(var ring=new Pen(Amber,2*unit)) g.DrawPath(ring,path);
            }
            TextRenderer.DrawText(g,Text,Font,ClientRectangle,!Enabled?Quiet:main?Color.White:Ink,
                TextFormatFlags.HorizontalCenter|TextFormatFlags.VerticalCenter|TextFormatFlags.EndEllipsis);
        }
    }
    // The steps of an installation as stops on a line. The line fills up as the work goes on.
    sealed class Track : Control {
        static readonly int[] Marks={6,12,18,72,84,100};
        int percent;
        bool failed;
        public string[] Names=new string[0];
        public int Percent { get { return percent; } set { percent=value;Invalidate(); } }
        public bool Failed { set { failed=value;Invalidate(); } }
        public Track() {
            SetStyle(ControlStyles.UserPaint|ControlStyles.AllPaintingInWmPaint|ControlStyles.OptimizedDoubleBuffer|ControlStyles.ResizeRedraw,true);
            SetStyle(ControlStyles.Selectable,false);
        }
        protected override void OnPaint(PaintEventArgs e) {
            var g=e.Graphics;
            float unit=g.DpiX/96f,y=22*unit,side=46*unit;
            g.Clear(Parent.BackColor);
            g.SmoothingMode=SmoothingMode.AntiAlias;
            int n=Names.Length;
            float gap=(Width-side*2)/(n-1);
            int now=Marks.Count(m=>m<=percent)-1;
            using(var rest=new Pen(Pale,7*unit)) using(var done=new Pen(Green,7*unit)) {
                g.DrawLine(rest,side,y,side+gap*(n-1),y);
                if(now>=0) {
                    float part=now+1<Marks.Length?(percent-Marks[now])/(float)(Marks[now+1]-Marks[now]):0;
                    g.DrawLine(done,side,y,Math.Min(side+gap*(n-1),side+gap*(now+part)),y);
                }
            }
            for(int i=0;i<n;i++) {
                float x=side+gap*i;
                bool past=i<now||percent>=100,here=i==now&&!past,bad=here&&failed;
                float r=(here?11:past?11:9)*unit;
                if(here) using(var halo=new SolidBrush(bad?Color.FromArgb(253,240,237):Color.FromArgb(207,230,225))) g.FillEllipse(halo,x-17*unit,y-17*unit,34*unit,34*unit);
                using(var fill=new SolidBrush(past?Green:bad?Red:Color.White)) g.FillEllipse(fill,x-r,y-r,r*2,r*2);
                if(past) using(var tick=new Pen(Color.White,2.2f*unit)) {
                    tick.StartCap=tick.EndCap=LineCap.Round;
                    g.DrawLines(tick,new[]{new PointF(x-4.5f*unit,y+.5f*unit),new PointF(x-1.2f*unit,y+3.8f*unit),new PointF(x+4.8f*unit,y-3.6f*unit)});
                } else if(!bad) using(var ring=new Pen(here?Green:Pale,(here?5:4)*unit)) {
                    float q=r-ring.Width/2;
                    g.DrawEllipse(ring,x-q,y-q,q*2,q*2);
                }
                var area=new Rectangle((int)(x-gap/2),(int)(y+22*unit),(int)gap,(int)(24*unit));
                using(var font=new Font(Font,here?FontStyle.Bold:FontStyle.Regular))
                    TextRenderer.DrawText(g,Names[i],font,area,here||past?Ink:Quiet,TextFormatFlags.HorizontalCenter|TextFormatFlags.Top|TextFormatFlags.NoPadding);
            }
        }
    }
    sealed class Mark : Control {
        public Mark() { SetStyle(ControlStyles.UserPaint|ControlStyles.AllPaintingInWmPaint|ControlStyles.OptimizedDoubleBuffer,true); }
        protected override void OnPaint(PaintEventArgs e) {
            var g=e.Graphics;
            float u=Width/26f;
            g.Clear(Parent.BackColor);
            g.SmoothingMode=SmoothingMode.AntiAlias;
            using(var line=new Pen(Green,4.4f*u)) using(var path=new GraphicsPath()) {
                line.StartCap=line.EndCap=LineCap.Round;
                path.AddLine(4*u,7*u,17*u,7*u);
                path.AddArc(11.2f*u,7*u,11.6f*u,11.6f*u,-90,180);
                path.AddLine(17*u,18.6f*u,11*u,18.6f*u);
                g.DrawPath(line,path);
            }
            using(var ring=new Pen(Color.FromArgb(44,74,134),3.4f*u)) {
                g.FillEllipse(Brushes.White,2.8f*u,15*u,7.2f*u,7.2f*u);
                g.DrawEllipse(ring,2.8f*u,15*u,7.2f*u,7.2f*u);
            }
        }
    }
    static int Interactive() {
        Application.EnableVisualStyles();
        int rc=1;
        using(var window=new Form()) {
            window.Font=new Font("Microsoft YaHei UI",10);
            window.AutoScaleDimensions=new SizeF(96,96);
            window.AutoScaleMode=AutoScaleMode.Dpi;
            window.ClientSize=new Size(720,440);
            window.FormBorderStyle=FormBorderStyle.FixedDialog;
            window.BackColor=Paper;
            window.ForeColor=Ink;
            window.MaximizeBox=false;
            window.StartPosition=FormStartPosition.CenterScreen;
            window.Icon=Icon.ExtractAssociatedIcon(Application.ExecutablePath);
            var family=window.Font.FontFamily;
            var mark=new Mark{Left=38,Top=28,Width=30,Height=30};
            var name=new Label{Left=78,Top=30,Width=300,Height=28,Font=new Font(family,12,FontStyle.Bold)};
            var english=new Pill(false){Left=524,Top=26,Width=84,Height=34,Text="English"};
            var chinese=new Pill(false){Left=612,Top=26,Width=70,Height=34,Text="中文"};
            var title=new Label{Left=36,Top=86,Width=646,Height=46,Font=new Font(family,21,FontStyle.Bold)};
            var first=new Label{Left=38,Top=136,Width=644,Height=25,Font=new Font(family,10.5f,FontStyle.Bold)};
            var info=new Label{Left=38,Top=161,Width=644,Height=46,ForeColor=Quiet};
            track=new Track{Left=16,Top=218,Width=688,Height=72};
            headline=new Label{Left=38,Top=302,Width=644,Height=50,ForeColor=Quiet,AutoEllipsis=true};
            var go=new Pill(true){Left=36,Top=366,Width=196,Height=46,Font=new Font(family,11,FontStyle.Bold)};
            var openFolder=new Pill(false){Left=242,Top=366,Width=176,Height=46,Font=new Font(family,11),Visible=false};
            openFolder.Click+=(sender,e)=>Process.Start(new ProcessStartInfo(root){UseShellExecute=true});
            window.Controls.AddRange(new Control[]{go,openFolder,english,chinese,mark,name,title,first,info,track,headline});
            window.AcceptButton=go;
            bool busy=false;
            bool updating=File.Exists(Path.Combine(root,"channel.json"));
            Action paint=delegate{
                window.Text=TextFor("ShipPilot setup","发货留证 安装程序");
                name.Text=TextFor("ShipPilot","发货留证");
                english.Chosen=!Chinese;chinese.Chosen=Chinese;
                english.Invalidate();chinese.Invalidate();
                track.Names=Chinese?new[]{"检查电脑","核验签名","解压","逐项核对","试启动"}:new[]{"Check PC","Signature","Unpack","Verify","Test start"};
                track.Invalidate();
                openFolder.Text=TextFor("Open folder","打开程序目录");
                if(rc==0) {
                    title.Text=TextFor("ShipPilot is ready","装好了");
                    first.Text=TextFor("Next, choose what this PC will be used for.","下一步：选好这台电脑的用途。");
                    info.Text=TextFor("Next time, open ShipPilot.exe in the program folder. You can pin it to the Start menu.","下次打开程序目录里的 ShipPilot.exe 就行，也可以把它固定到开始菜单。");
                    headline.Text=root;
                    go.Text=TextFor("Open ShipPilot","打开发货留证");
                } else if(rc==1) {
                    title.Text=updating?TextFor("Update ShipPilot","更新发货留证"):TextFor("Install ShipPilot","安装发货留证");
                    first.Text=TextFor("Close the workbench, stations and central service first.","请先关闭工作台、工位和中央服务。");
                    info.Text=TextFor("Business data is kept apart and is not touched. Everything needed is included, so no Python or Node.js is required.","业务数据单独存放，不会被改动。需要的东西都在里面，不用另装 Python 或 Node.js。");
                    headline.Text=TextFor("Installs to ","安装到 ")+root;
                    go.Text=updating?TextFor("Verify and update","核验并更新"):TextFor("Install","开始安装");
                }
            };
            paint();
            Action<bool> speak=delegate(bool zh){
                if(Chinese==zh) return;
                Chinese=zh;
                paint();
                try { Microsoft.Win32.Registry.SetValue(Settings,"Language",Chinese?"zh-CN":"en"); }
                catch(Exception){headline.Text=TextFor("Language changed for this window only.","语言仅在本窗口生效。");}
            };
            english.Click+=(sender,e)=>speak(false);
            chinese.Click+=(sender,e)=>speak(true);
            window.FormClosing+=(sender,e)=>{e.Cancel=busy;};
            var task=new BackgroundWorker();
            task.DoWork+=(sender,e)=>{e.Result=Install();};
            task.RunWorkerCompleted+=(sender,e)=>{
                busy=false;go.Enabled=true;
                if(e.Error!=null) {
                    rc=2;track.Failed=true;
                    title.Text=TextFor("It was not installed","没有装上");
                    first.Text=TextFor("Your data and the earlier version are unchanged.","你的数据和原来的版本都没有变化。");
                    info.Text="";
                    headline.ForeColor=Red;headline.Text=Error(e.Error);
                    go.Text=TextFor("Close","关闭");
                    return;
                }
                rc=0;openFolder.Visible=true;english.Enabled=chinese.Enabled=true;paint();
            };
            go.Click+=(sender,e)=>{
                if(rc==0) { Process.Start(Path.Combine(root,"ShipPilot.exe"));window.Close(); }
                else if(rc==2) window.Close();
                else {
                    busy=true;go.Enabled=english.Enabled=chinese.Enabled=false;
                    title.Text=updating?TextFor("Updating…","正在更新…"):TextFor("Installing…","正在安装…");
                    go.Text=TextFor("Working…","处理中…");task.RunWorkerAsync();
                }
            };
            Application.Run(window);
        }
        return rc;
    }
#endif
}

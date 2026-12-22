using System;
using System.IO;
using System.Drawing;
using System.Windows.Forms;
using Microsoft.Web.WebView2.Core;
using Microsoft.Web.WebView2.WinForms;
using System.Runtime.InteropServices;
using System.Threading.Tasks;
using System.Diagnostics;
using System.Reflection;

[assembly: AssemblyTitle("PersianDeID Studio")]
[assembly: AssemblyProduct("PersianDeID")]
[assembly: AssemblyCompany("Ali Ahmadi")]
class StudioWindow : Form {
    readonly WebView2 view = new WebView2();
    readonly string profile;
    readonly Uri page;
    [DllImport("user32.dll")] static extern bool SetProcessDPIAware();
    [DllImport("shell32.dll",CharSet=CharSet.Unicode)] static extern int SetCurrentProcessExplicitAppUserModelID(string id);
    [STAThread] static int Main(string[] args) {
        try {
            SetProcessDPIAware();
            SetCurrentProcessExplicitAppUserModelID("PersianDeID.Studio.Desktop");
            Application.EnableVisualStyles();
            Application.SetCompatibleTextRenderingDefault(false);
            CoreWebView2Environment.SetLoaderDllFolderPath(AppDomain.CurrentDomain.BaseDirectory);
            string version=CoreWebView2Environment.GetAvailableBrowserVersionString();
            if(String.IsNullOrEmpty(version)) throw new InvalidOperationException();
            if(args.Length==1 && args[0]=="--probe") return 0;
            if(args.Length!=1) return 2;
            Uri target=new Uri(Console.ReadLine());
            if(target.Scheme!="http" || target.Host!="127.0.0.1" || target.UserInfo!="")return 2;
            using(var f=new StudioWindow(target,args[0]))Application.Run(f);
            return Environment.ExitCode;
        }catch(Exception e) {
            Fail(e);return 1;
        }
    }
    static void Fail(Exception ex){
        Environment.ExitCode=1;
        MessageBox.Show("پنجرهٔ برنامه باز نشد. نصب یا به‌روزرسانی Microsoft Edge WebView2 Runtime را بررسی کنید.\n"+ex.GetType().Name+" (0x"+ex.HResult.ToString("X")+")","PersianDeID Studio",MessageBoxButtons.OK,MessageBoxIcon.Error);
    }
    StudioWindow(Uri target,string folder){
        page=target;profile=folder;
        Text="PersianDeID Studio";Icon=Icon.ExtractAssociatedIcon(Application.ExecutablePath);
        StartPosition=FormStartPosition.CenterScreen;
        Size=new Size(1240,820);MinimumSize=new Size(680,480); WindowState=FormWindowState.Maximized;
        view.Dock=DockStyle.Fill;Controls.Add(view);
        Shown+=OpenStudio;
    }
    async void OpenStudio(object sender,EventArgs args){
        try {
            var env=await CoreWebView2Environment.CreateAsync(null,profile,null);
            var options=env.CreateCoreWebView2ControllerOptions();
            options.IsInPrivateModeEnabled=true;
            await view.EnsureCoreWebView2Async(env,options);
            if(IsDisposed)return;
            var web=view.CoreWebView2;
            web.Settings.AreDevToolsEnabled=false;
            web.Settings.AreHostObjectsAllowed=false;
            web.Settings.IsWebMessageEnabled=false;
            web.Settings.AreBrowserAcceleratorKeysEnabled=false;
            web.Settings.IsStatusBarEnabled=false;
            web.Settings.IsPasswordAutosaveEnabled=false;
            web.Settings.IsGeneralAutofillEnabled=false;
            web.Settings.AreDefaultContextMenusEnabled=false;
            web.NewWindowRequested+=(s,e)=>e.Handled=true;
            web.NavigationStarting+=(s,e)=>{
                if(e.Uri!=page.AbsoluteUri && !e.Uri.StartsWith("blob:"+page.GetLeftPart(UriPartial.Authority)+"/",StringComparison.Ordinal))e.Cancel=true;
            };
            web.DownloadStarting+=SaveFile;
            web.Navigate(page.AbsoluteUri);
        }catch(Exception ex){if(!IsDisposed){Fail(ex);Close();}}
    }
    void SaveFile(object sender,CoreWebView2DownloadStartingEventArgs e) {
        var def=e.GetDeferral();
        BeginInvoke((Action)delegate {
            try {
                string name=Path.GetFileName(e.ResultFilePath);
                string ext=Path.GetExtension(name).ToLowerInvariant();
                if(!Array.Exists(new[]{".docx",".pdf",".txt",".json"},v=>v==ext)){e.Cancel=true;return;}
                using(var dialog=new SaveFileDialog {FileName=name,Filter=ext.Substring(1).ToUpperInvariant()+"|*"+ext,DefaultExt=ext.Substring(1),RestoreDirectory=true}){
                    if(dialog.ShowDialog(this)!=DialogResult.OK || !dialog.FileName.EndsWith(ext,StringComparison.OrdinalIgnoreCase)){e.Cancel=true;return;}
                    e.ResultFilePath=dialog.FileName;e.Handled=true;
                    var op=e.DownloadOperation;
                    op.StateChanged+=(s,ev)=>{
                        if(op.State==CoreWebView2DownloadState.Interrupted && !IsDisposed)
                            BeginInvoke((Action)(()=>MessageBox.Show(this,"ذخیرهٔ فایل کامل نشد.","PersianDeID")));
                    };
                }
            }catch{e.Cancel=true;}finally{def.Complete();}
        });
    }
}

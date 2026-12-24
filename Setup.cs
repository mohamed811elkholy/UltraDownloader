using System;
using System.IO;
using System.IO.Compression;
using System.Windows.Forms;
using System.Diagnostics;
using System.Reflection;
class Install {
 [STAThread] static void Main(){
 string dir=Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData),"Programs","Ultra Downloader");
 if(MessageBox.Show("Install Ultra Downloader 1.1.0 and create a desktop shortcut?\n"+dir,"Ultra Downloader",MessageBoxButtons.OKCancel)!=DialogResult.OK)return;
 try{
 using(var file=Assembly.GetExecutingAssembly().GetManifestResourceStream("portable.zip"))
 using(var zip=new ZipArchive(file)){
 foreach(var e in zip.Entries){
 var p=Path.GetFullPath(Path.Combine(dir,e.FullName));
 if(!p.StartsWith(dir+"\\",StringComparison.OrdinalIgnoreCase))throw new IOException();
 Directory.CreateDirectory(Path.GetDirectoryName(p));
 if(e.Name.Length>0)e.ExtractToFile(p,true);
 }}
 dynamic shell=Activator.CreateInstance(Type.GetTypeFromProgID("WScript.Shell"));
 dynamic link=shell.CreateShortcut(Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.DesktopDirectory),"Ultra Downloader.lnk"));
 link.TargetPath=Path.Combine(dir,"Ultra Downloader.exe");
 link.WorkingDirectory=dir;
 link.Save();
 Process.Start(Path.Combine(dir,"Ultra Downloader.exe"));
 }catch(Exception e){MessageBox.Show(e.Message,"Ultra Downloader");}
 }
}

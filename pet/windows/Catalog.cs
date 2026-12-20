using System;
using System.Collections.Generic;
using System.Diagnostics;
using System.IO;
using System.Linq;
using System.Net;
using System.Runtime.Serialization;
using System.Text.RegularExpressions;

namespace TashanStone
{
    [DataContract] internal sealed class Plugin
    {
        [DataMember] public string id;
        [DataMember] public string name;
        [DataMember] public string tagline;
        [DataMember] public string version;
        [DataMember] public string widget;

        internal bool Valid()
        {
            return Regex.IsMatch(id ?? "", @"\A[a-z0-9][a-z0-9_-]{0,62}\z") &&
                !String.IsNullOrWhiteSpace(name) && name.Length<=64 &&
                Catalog.VersionOf(version)!=null && widget=="plugins/"+id+"/widget.html";
        }

        internal Uri Address(string site)
        {
            if (!Valid()) throw new InvalidDataException();
            // Rebuild the URL from the validated ID, never execute a URL from JSON.
            return new Uri(new Uri(site), "plugins/"+id+"/widget.html");
        }
    }

    [DataContract] internal sealed class Catalog
    {
        [DataMember] public int schema;
        [DataMember] public Plugin[] plugins;
        internal static readonly Version Current=VersionOf(typeof(Catalog).Assembly.GetName().Version.ToString(3));
        internal static readonly string UserAgent="TashanPet-Windows/"+Current;
        internal static Version VersionOf(string s)
        {
            Version version;
            return Regex.IsMatch(s ?? "", @"\A[0-9]{1,5}\.[0-9]{1,5}\.[0-9]{1,5}\z") &&
                Version.TryParse(s,out version) ? version : null;
        }

        internal static Plugin[] Builtin()
        {
            using (var stream=typeof(Catalog).Assembly.GetManifestResourceStream("registry.json"))
                return Merge(new Plugin[0],Cloud.Read<Catalog>(Cloud.Bounded(stream,524288)));
        }
        internal static Plugin[] Merge(Plugin[] bundled,Catalog remote)
        {
            if (remote==null || remote.schema!=1 || remote.plugins==null || remote.plugins.Length>250)
                throw new InvalidDataException();
            var list=new List<Plugin>(bundled);
            foreach (var p in remote.plugins) {
                if (p==null || !p.Valid()) continue;
                int i=list.FindIndex(x=>x.id==p.id);
                if (i<0) list.Add(p);
                else if (VersionOf(p.version)>VersionOf(list[i].version)) list[i]=p;
            }
            return list.ToArray();
        }

        // Public endpoints have no reason to receive a device token or a session cookie.
        internal static T Fetch<T>(string site,string route)
        {
            var req=(HttpWebRequest)WebRequest.Create(new Uri(new Uri(site),route));
            req.UserAgent=UserAgent;
            req.Accept="application/json";
            req.AllowAutoRedirect=false;
            req.Headers[HttpRequestHeader.CacheControl]="no-cache";
            req.Timeout=req.ReadWriteTimeout=8000;
            using (var res=(HttpWebResponse)req.GetResponse()) {
                if (res.StatusCode!=HttpStatusCode.OK ||
                    !res.ContentType.StartsWith("application/json",StringComparison.OrdinalIgnoreCase))
                    throw new InvalidDataException();
                using (var s=res.GetResponseStream()) return Cloud.Read<T>(Cloud.Bounded(s,524288));
            }
        }

        internal static void OpenWidget(Uri uri)
        {
            // Standalone Edge app window, no native host bindings, no runtime to install.
            foreach (var folder in new [] {Environment.SpecialFolder.ProgramFilesX86,Environment.SpecialFolder.ProgramFiles}) {
                string root=Environment.GetFolderPath(folder);
                if (String.IsNullOrEmpty(root)) continue;
                string exe=Path.Combine(root,@"Microsoft\Edge\Application\msedge.exe");
                if (!File.Exists(exe)) continue;
                try {
                    var start=new ProcessStartInfo(exe,"--app=\""+uri.AbsoluteUri+"\" --window-size=410,640");
                    start.UseShellExecute=false;
                    using (Process.Start(start)) { }
                    return;
                } catch (System.ComponentModel.Win32Exception) { }
            }
            Process.Start(new ProcessStartInfo(uri.AbsoluteUri){ UseShellExecute=true });
        }
    }

    [DataContract] internal sealed class SeenPlugins
    {
        [DataMember] public string site;
        [DataMember] public string[] ids;

        internal static HashSet<string> Read(string file,string site)
        {
            try {
                using (var s=File.OpenRead(file)) {
                    var x=Cloud.Read<SeenPlugins>(Cloud.Bounded(s,32768));
                    if (x.site==site && x.ids!=null) return new HashSet<string>(x.ids);
                }
            } catch (Exception) { } // Missing or corrupt cosmetic data never blocks the store.
            return new HashSet<string>();
        }

        internal static void Save(string file,string site,Plugin[] plugins)
        {
            var value=new SeenPlugins {site=site,ids=plugins.Select(p=>p.id).ToArray()};
            Directory.CreateDirectory(Path.GetDirectoryName(file));
            string staging=file+"."+Guid.NewGuid().ToString("N")+".tmp";
            using (var s=new FileStream(staging, FileMode.CreateNew, FileAccess.Write, FileShare.None)) {
                var bytes=Cloud.Encode(value);
                s.Write(bytes,0,bytes.Length);
                s.Flush(true);
            }
            if (File.Exists(file)) File.Replace(staging,file,null);
            else File.Move(staging,file);
        }
    }
}

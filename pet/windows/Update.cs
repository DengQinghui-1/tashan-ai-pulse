using System;
using System.Diagnostics;
using System.IO;
using System.Net;
using System.Reflection;
using System.Runtime.Serialization;
using System.Security.Cryptography;
using System.Text;
using System.Text.RegularExpressions;

namespace TashanStone
{
    [DataContract] internal sealed class ReleaseInfo
    {
        [DataMember] public bool ok;
        [DataMember] public string version;
    }

    internal static class Update
    {
        // Do not accept commands, file paths or download origins from pet-release.
        internal const string Releases="https://github.com/TashanGKD/tashan-ai-pulse/releases";
        const string Name="TashanPet.exe";

        internal static bool Trusted(Uri uri)
        {
            if (uri==null || !uri.IsAbsoluteUri || uri.Scheme!="https" || !uri.IsDefaultPort ||
                uri.UserInfo.Length!=0 || uri.Fragment.Length!=0) return false;
            return uri.Host=="github.com" || uri.Host=="release-assets.githubusercontent.com" ||
                   uri.Host=="objects.githubusercontent.com";
        }

        static byte[] Asset(string url, int limit)
        {
            Uri target=new Uri(url);
            for (int i=0;i<4 && Trusted(target);i++) {
                var request=(HttpWebRequest)WebRequest.Create(target);
                request.AllowAutoRedirect=false;
                request.Timeout=request.ReadWriteTimeout=20000;
                request.UserAgent=Catalog.UserAgent;
                using (var res=(HttpWebResponse)request.GetResponse()) {
                    if ((int)res.StatusCode>=300 && (int)res.StatusCode<400) {
                        target=new Uri(target,res.Headers[HttpResponseHeader.Location]);
                        continue;
                    }
                    if (res.StatusCode!=HttpStatusCode.OK || res.ContentLength>limit)
                        throw new InvalidDataException();
                    using (var s=res.GetResponseStream()) return Cloud.Bounded(s,limit);
                }
            }
            throw new InvalidDataException();
        }

        internal static bool Matches(byte[] data, string sums)
        {
            var lines=Regex.Matches(sums,@"(?im)^([0-9a-f]{64})[ \t]+\*?TashanPet\.exe[ \t]*\r?$");
            if (lines.Count!=1 || data.Length==0) return false;
            using (var hash=SHA256.Create()) {
                string actual=BitConverter.ToString(hash.ComputeHash(data)).Replace("-","");
                return String.Equals(actual,lines[0].Groups[1].Value,StringComparison.OrdinalIgnoreCase);
            }
        }

        internal static byte[] Download(Version version)
        {
            if (version==null || version<=Catalog.Current) throw new InvalidDataException();
            string root=Releases+"/download/v"+version.ToString(3)+"/";
            string sums=Encoding.UTF8.GetString(Asset(root+"SHA256SUMS.txt",16384)).TrimStart('\uFEFF');
            byte[] data=Asset(root+Name,16*1024*1024);
            if (!Matches(data,sums)) throw new InvalidDataException();
            return data;
        }

        internal static void Install(byte[] data,Version version)
        {
            string target=Assembly.GetExecutingAssembly().Location;
            if (version==null || version<=Catalog.Current ||
                !String.Equals(Path.GetFileName(target),Name,StringComparison.OrdinalIgnoreCase))
                throw new InvalidOperationException();
            string stamp=Guid.NewGuid().ToString("N");
            string stage=target+"."+stamp+".tmp";
            string backup=target+"."+Catalog.Current+"."+stamp+".bak";
            using (var f=new FileStream(stage,FileMode.CreateNew,FileAccess.Write,FileShare.None)) {
                f.Write(data,0,data.Length);
                f.Flush(true);
            }
            try {
                var assembly=AssemblyName.GetAssemblyName(stage);
                if (assembly.Name!="TashanPet" || assembly.Version.ToString(3)!=version.ToString(3))
                    throw new InvalidDataException();
                Replace(target,stage,backup,delegate {
                    using (var child=Process.Start(new ProcessStartInfo(target,"--after-update")
                        {UseShellExecute=false,WorkingDirectory=Path.GetDirectoryName(target)})) {
                        if (child==null) throw new InvalidOperationException();
                    }
                });
            } finally {
                // Only our newly generated temporary download can be left here.
                if (File.Exists(stage)) File.Delete(stage);
            }
        }

        internal static void Replace(string target,string stage,string backup,Action launch)
        {
            // Rename within one directory. Never overwrite an existing recovery copy.
            File.Move(target,backup);
            bool installed=false;
            try {
                File.Move(stage,target);
                installed=true;
                launch();
            } catch {
                if (installed) File.Move(target,stage);
                File.Move(backup,target);
                throw;
            }
        }
    }
}

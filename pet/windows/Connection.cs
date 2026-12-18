using System;
using System.IO;
using System.Runtime.InteropServices;
using System.Runtime.Serialization;
using System.Security.Cryptography;
using System.Text;
using System.Text.RegularExpressions;

namespace TashanStone
{
    [DataContract] internal sealed class Connection
    {
        [DataMember(Name="base_url")] internal string Site;
        [DataMember(Name="token")] internal string Token;
        internal const string Official = "https://preview.tashan.ac.cn/quota/";
        internal string Origin { get { return new Uri(Site).GetLeftPart(UriPartial.Authority); } }
        internal bool Online { get { return !String.IsNullOrEmpty(Token); } }

        internal static Connection Create(string address, string token)
        {
            Uri u;
            if (!Uri.TryCreate(address, UriKind.Absolute, out u) || u.UserInfo.Length != 0 ||
                u.Query.Length != 0 || u.Fragment.Length != 0 || u.Host.Length == 0 ||
                !(u.Scheme == "https" || (u.Scheme == "http" && (u.Host == "127.0.0.1" || u.Host == "localhost" || u.Host == "[::1]"))))
                throw new InvalidDataException();
            if (token == null || !Regex.IsMatch(token, @"\A[a-zA-Z0-9._~+=/-]{8,512}\z"))
                throw new InvalidDataException();
            return new Connection { Site = u.AbsoluteUri.TrimEnd('/') + "/", Token = token };
        }

        [DllImport("shell32.dll", CharSet=CharSet.Unicode)]
        static extern IntPtr CommandLineToArgvW(string text, out int size);
        [DllImport("kernel32.dll")]
        static extern IntPtr LocalFree(IntPtr p);

        // Parse only a direct agent.py registration. Do not run or print its arguments.
        internal static Connection Agent(string args)
        {
            int count;
            IntPtr ptr = CommandLineToArgvW("python " + args, out count);
            if (ptr == IntPtr.Zero) return null;
            try {
                string[] a = new string[count];
                for (int i = 0; i < count; i++)
                    a[i] = Marshal.PtrToStringUni(Marshal.ReadIntPtr(ptr, i * IntPtr.Size));
                int script = Array.FindIndex(a, v => v.EndsWith(@"\agent.py",StringComparison.OrdinalIgnoreCase)
                    || v.EndsWith("/agent.py",StringComparison.OrdinalIgnoreCase) || v == "agent.py");
                if (script < 1 || Array.IndexOf(a, "--dry-run") >= 0) return null;
                string url = null, key = null;
                for (int i = script+1; i < count; i++){
                    if (a[i]=="--server" && i+1<count) url=a[++i];
                    else if (a[i]=="--token" && i+1<count) key=a[++i];
                    else if (a[i].StartsWith("--server=")) url=a[i].Substring(9);
                    else if (a[i].StartsWith("--token=")) key=a[i].Substring(8);
                }
                const string suffix="/api/ingest";
                if (url==null || !url.EndsWith(suffix,StringComparison.Ordinal) || String.IsNullOrEmpty(key) || key=="dry-run")
                    return null;
                return Create(url.Substring(0,url.Length-suffix.Length),key);
            } finally { LocalFree(ptr); }
        }

        static Connection Scheduled()
        {
            try {
                dynamic service = Activator.CreateInstance(Type.GetTypeFromProgID("Schedule.Service",true));
                service.Connect();
                dynamic actions = service.GetFolder(@"\").GetTask("TashanQuotaSync").Definition.Actions;
                if (actions.Count != 1) return null;
                dynamic action = actions[1];
                if ((int)action.Type != 0) return null;
                string exe = Path.GetFileNameWithoutExtension(((string)action.Path).Trim('"'));
                if (!Regex.IsMatch(exe, @"^(pyw?|python(w|3)?)$",RegexOptions.IgnoreCase)) return null;
                return Agent((string)action.Arguments);
            } catch (COMException) { return null; }
              catch (UnauthorizedAccessException) { return null; }
              catch (FileNotFoundException) { return null; }
              catch (DirectoryNotFoundException) { return null; }
        }

        // Same per-user configuration as pet/mac. Never mix a key from one
        // provider with another provider's base URL.
        internal static Connection Load()
        {
            string json = Path.Combine(Cloud.Home, "pet_config.json");
            if (File.Exists(json)) {
                if (new FileInfo(json).Length > 65536) throw new InvalidDataException();
                Connection c = Cloud.Read<Connection>(File.ReadAllBytes(json));
                return Create(c.Site ?? Official, c.Token);
            }
            Connection fromTask = Scheduled();
            if (fromTask != null) return fromTask;
            string path = Path.Combine(Cloud.Home, "ingest.dpapi");
            if (!File.Exists(path)) return new Connection { Site = Official };
            if (new FileInfo(path).Length > 65536) throw new InvalidDataException();
            byte[] data = ProtectedData.Unprotect(File.ReadAllBytes(path), null, DataProtectionScope.CurrentUser);
            try {
                string token = Encoding.ASCII.GetString(data);
                if (!token.StartsWith("tq_",StringComparison.Ordinal)) throw new InvalidDataException();
                return Create(Official, token);
            } finally { Array.Clear(data, 0, data.Length); }
        }
    }
}

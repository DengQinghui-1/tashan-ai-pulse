using System;
using System.IO;
using System.Net;
using System.Net.Sockets;
using System.Text;
using System.Collections.Generic;

namespace TashanStone
{
    // Wire format used by the official dashboard. Bind only the local IPv4 interface.
    // Only show, hide and sync. No data returned to callers.
    internal sealed class Bridge : IDisposable
    {
        public const int Port=18799;
        readonly TcpListener server;
        readonly int port;
        internal Bridge(int controlPort=Port)
        {
            port=controlPort;
            server=new TcpListener(IPAddress.Loopback,port);
        }
        volatile bool stopping;
        internal volatile string AllowedOrigin;
        Action<string> dispatch;

        public bool Start(Action<string> callback)
        {
            dispatch=callback;
            try {
                server.ExclusiveAddressUse=true;
                server.Start(8);
                server.BeginAcceptTcpClient(Accept,null);
                return true;
            } catch(SocketException){ Dispose(); return false; }
        }
        void Accept(IAsyncResult ar)
        {
            TcpClient c=null;
            try {
                c=server.EndAcceptTcpClient(ar);
                if(!stopping)server.BeginAcceptTcpClient(Accept,null);
                c.ReceiveTimeout=1000; c.SendTimeout=1000;
                using(var ns=c.GetStream()){
                    var buf=new byte[8192]; int n=0;
                    DateTime until=DateTime.UtcNow.AddMilliseconds(1250);
                    while(n<buf.Length && DateTime.UtcNow<until){
                        int got=ns.Read(buf,n,buf.Length-n);
                        if(got==0) return;
                        n+=got;
                        string head=Encoding.ASCII.GetString(buf,0,n);
                        if(head.IndexOf("\r\n\r\n",StringComparison.Ordinal)<0)continue;
                        string cmd;
                        string origin=AllowedOrigin;
                        int result=Validate(head,origin,out cmd,port);
                        if(result==200 && !stopping)dispatch(cmd);
                        string body=result==200?"{\"ok\":true}":"";
                        string status=result==200?"200 OK":result==204?"204 No Content":"403 Forbidden";
                        string cors=result==403?"":"Access-Control-Allow-Origin: "+origin+"\r\n"+
                           "Access-Control-Allow-Methods: GET, OPTIONS\r\nAccess-Control-Allow-Private-Network: true\r\nVary: Origin\r\n";
                        byte[] reply=Encoding.ASCII.GetBytes("HTTP/1.1 "+status+"\r\n"+cors+
                             "Cache-Control: no-store\r\nContent-Type: application/json\r\nContent-Length: "+body.Length+
                             "\r\nConnection: close\r\n\r\n"+body);
                        ns.Write(reply,0,reply.Length);
                        return;
                    }
                }
            } catch(IOException){} catch(SocketException){} catch(InvalidOperationException){}
            finally { if(c!=null)c.Close(); }
        }
        internal static int Validate(string head, string allowedOrigin, out string command, int controlPort=Port)
        {
            command=null;
            if(String.IsNullOrEmpty(allowedOrigin) || !head.EndsWith("\r\n\r\n",StringComparison.Ordinal) || head.Length>8192)return 403;
            string[] lines=head.Split(new[]{"\r\n"},StringSplitOptions.None);
            string[] parts=lines[0].Split(' ');
            if(parts.Length!=3||parts[2]!="HTTP/1.1")return 403;
            if(parts[1]!="/show" && parts[1]!="/hide" && parts[1]!="/sync")return 403;
            var fields=new Dictionary<string,string>(StringComparer.OrdinalIgnoreCase);
            for(int i=1;i<lines.Length-2;i++){
                int p=lines[i].IndexOf(':');
                if(p<1)return 403;
                string k=lines[i].Substring(0,p).Trim();
                if(fields.ContainsKey(k)) return 403;
                fields.Add(k,lines[i].Substring(p+1).Trim());
            }
            string host,origin,method;
            if(!fields.TryGetValue("Host",out host) || host!="127.0.0.1:"+controlPort.ToString(System.Globalization.CultureInfo.InvariantCulture) ||
                !fields.TryGetValue("Origin",out origin) || origin!=allowedOrigin ||
                fields.ContainsKey("Transfer-Encoding")||fields.ContainsKey("Authorization")||
                (fields.ContainsKey("Content-Length")&&fields["Content-Length"]!="0"))return 403;
            if(parts[0]=="OPTIONS" && fields.TryGetValue("Access-Control-Request-Method",out method) && method=="GET")return 204;
            if(parts[0]!="GET")return 403;
            command=parts[1];return 200;
        }
        public void Dispose(){ stopping=true;server.Stop(); }
    }
}

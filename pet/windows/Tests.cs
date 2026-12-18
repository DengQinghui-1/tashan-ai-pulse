using System;
using System.IO;
using System.Text;
using System.Windows;
using System.Windows.Controls;
using System.Windows.Media;
using System.Windows.Media.Imaging;
using System.Windows.Threading;

namespace TashanStone
{
    // Separate test executable. The default run never opens a real user config.
    internal static class Tests
    {
        static void Check(bool ok,string reason)
        {
            if (!ok) throw new Exception(reason);
        }
        static void Preview(Pet pet, string name)
        {
            var scene=pet.Find<StackPanel>("Scene");
            scene.Measure(new Size(346,Double.PositiveInfinity));
            double h=scene.DesiredSize.Height;
            scene.Arrange(new Rect(0,0,346,h));
            scene.UpdateLayout();
            Check(h < 665 && h>130,"Unexpected panel height: "+h);
            var bmp = new RenderTargetBitmap(692,(int)Math.Ceiling(h*2+36),192,192,PixelFormats.Pbgra32);
            var frame = new DrawingVisual();
            using (var ctx = frame.RenderOpen()){
                ctx.DrawRectangle(Brushes.WhiteSmoke,null,new Rect(0,0,346,h+18));
                ctx.DrawRectangle(new VisualBrush(scene) { ViewboxUnits=BrushMappingMode.Absolute,
                    Viewbox=new Rect((scene.ActualWidth-346)/2,-12,346,h+18), Stretch=Stretch.Fill },null,new Rect(0,0,346,h+18));
            }
            bmp.Render(frame);
            var enc = new PngBitmapEncoder();
            enc.Frames.Add(BitmapFrame.Create(bmp));
            using(var f=File.Create(name+".png")) enc.Save(f);
        }
        [STAThread]
        static int Main(string[] args)
        {
            try {
                var app = new Application { ShutdownMode=ShutdownMode.OnExplicitShutdown };
                if (args.Length != 0 && args[0] == "--read-only"){
                    var c = Connection.Load();
                    var d = Cloud.Request(c,null);
                    var cached = Cloud.Offline();
                    Console.WriteLine("Dashboard read OK. Visible={0}, stats={1}, local day={2}, inbox={3}",
                        d.pet_prefs.visible,d.member.today_calls>0,cached!=null && cached.member.today_calls>0,d.inbox!=null);
                    return 0;
                }
                if (args.Length == 2 && args[0] == "--fixture") {
                    int port=Int32.Parse(args[1]);
                    var fixture=Connection.Create("http://127.0.0.1:"+port+"/","synthetic-fixture-only");
                    using (var pet = new Pet(delegate { return fixture; },delegate { return null; },18798)){
                        pet.Win.Opacity=0;
                        pet.Start();
                        DateTime deadline=DateTime.UtcNow.AddSeconds(45);
                        var timer=new DispatcherTimer { Interval=TimeSpan.FromMilliseconds(80) };
                        int step=0;
                        timer.Tick+=delegate {
                            string text=pet.Find<TextBlock>("PetName").Text;
                            var uri=pet.Find<Image>("Stone").Source;
                            if (step==0 && text=="试验石" && pet.Win.IsVisible) {
                                if (pet.Find<TextBlock>("Letter").Text=="模拟传书正文") {
                                    pet.Panel(true,false);
                                    pet.Find<Button>("ReadLetter").RaiseEvent(new RoutedEventArgs(Button.ClickEvent));
                                    step=-1;
                                } else { Console.WriteLine("READY"); step++; }
                            }
                            else if (step==-1 && pet.Find<Border>("InboxCard").Visibility==Visibility.Collapsed &&
                                pet.Find<TextBlock>("TeamTotal").Text!="等待连接") {
                                pet.Panel(false,false);
                                Console.WriteLine("READ");
                                Console.WriteLine("READY");
                                step=1;
                            }
                            else if (step==1 && text=="青砚" && pet.Win.IsVisible) { Console.WriteLine("RENAMED"); step++; }
                            else if (step==2 && pet.IsSkin("lapis",uri)) { Console.WriteLine("SKIN"); step++; }
                            else if (step==3 && !pet.Win.IsVisible) { Console.WriteLine("HIDDEN"); step++; }
                            else if (step==4 && pet.Win.IsVisible) { Console.WriteLine("SHOWN"); timer.Stop(); app.Shutdown(0); }
                            if (DateTime.UtcNow>deadline) { Console.WriteLine("TIMEOUT "+step); app.Shutdown(1); }
                        };
                        timer.Start();
                        return app.Run();
                    }
                }
                string cmd;
                const string origin="https://example.test";
                string request="GET /show HTTP/1.1\r\nHost: 127.0.0.1:18799\r\nOrigin: "+origin+"\r\n\r\n";
                Check(Bridge.Validate(request,origin,out cmd)==200 && cmd=="/show","show");
                Check(Bridge.Validate(request.Replace("/show","/hide"),origin,out cmd)==200 && cmd=="/hide","hide");
                Check(Bridge.Validate(request.Replace("/show","/sync"),origin,out cmd)==200 && cmd=="/sync","sync");
                Check(Bridge.Validate(request,"https://other.invalid",out cmd)==403,"foreign");
                Check(Bridge.Validate(request.Replace("/show","/show?x=1"),origin,out cmd)==403,"query");
                Check(Bridge.Validate(request.Replace("127.0.0.1","localhost"),origin,out cmd)==403,"host");
                Check(Bridge.Validate(request.Replace("GET","OPTIONS").Replace("Origin:", "Access-Control-Request-Method: GET\r\nOrigin:"),origin,out cmd)==204,"preflight");
                Check(Bridge.Validate(request,null,out cmd)==403,"unconfigured");
                Check(Bridge.Validate(request.Replace("Origin:", "Origin: "+origin+"\r\nOrigin:"),origin,out cmd)==403,"duplicate origin");
                Check(Bridge.Validate(request.Replace("GET","POST"),origin,out cmd)==403,"method");
                Check(Bridge.Validate(request.Replace("Origin:", "Authorization: fake\r\nOrigin:"),origin,out cmd)==403,"authorization");
                var config=Connection.Agent("-B \"C:\\Example Home\\agent.py\" --server https://example.test/stats/api/ingest --token synthetic-key");
                Check(config.Site=="https://example.test/stats/" && config.Token=="synthetic-key","agent config");
                Check(Connection.Agent("unrelated.py --token synthetic-key")==null,"unrelated command");
                var testConfig=Cloud.Read<Connection>(Encoding.UTF8.GetBytes("{\"base_url\":\"https://example.test/pulse\",\"token\":\"test-only\"}"));
                Check(testConfig.Site=="https://example.test/pulse" && testConfig.Token=="test-only","pet_config.json");
                try { Connection.Create("http://example.test","synthetic-key"); throw new Exception("insecure URL"); }
                catch(InvalidDataException) {}
                string json=Encoding.UTF8.GetString(Cloud.Encode(new Preferences { visible=false }));
                Check(json=="{\"visible\":false}","partial patch");
                var cfg=Manifest.Current;
                Check(cfg.default_name=="小玉" && cfg.skins.Length==7 && cfg.nickname_limit==14,"manifest");
                var f=new Snapshot {member=new Member()};
                Check(cfg.Pose(f,1)=="thinking","idle");
                f.member.today_calls=1;
                Check(cfg.Pose(f,1)=="working","calls");
                f.member.today_cache=13;
                Check(cfg.Pose(f,1)=="reading","cache");
                f.team=new Team {active_members_20m=2};
                Check(cfg.Pose(f,0)=="collab" && cfg.Pose(f,1)=="reading","team");
                f.member.last_seen_sec_ago=1801;
                Check(cfg.Pose(f,0)=="sleep","away");
                f.quota=new Quota { five_hour_remaining_pct=14 };
                Check(cfg.Pose(f,0)=="sweat","quota overrides sleep");
                var now=new DateTime(2026,1,1,15,59,59,DateTimeKind.Utc);
                var path=Path.GetTempFileName();
                try {
                    string sample="{\"version\":1,\"date\":\"2026-01-01\",\"member\":{\"today_calls\":4,\"today_input\":10,\"today_output\":12,\"today_cache\":20,\"today_human_min\":7,\"today_ai_min\":6,\"today_ai_only_min\":3,\"today_human_turns\":1}}";
                    File.WriteAllText(path,sample);
                    Check(Cloud.ReadDay(path,now).member.today_calls==4,"local day");
                    Check(Cloud.ReadDay(path,now.AddSeconds(1))==null,"midnight at UTC+8");
                    File.WriteAllText(path,sample.Replace("version\":1","version\":2"));
                    Check(Cloud.ReadDay(path,now)==null,"future schema");
                } finally { File.Delete(path); }
                var data=new Snapshot { member=new Member{ today_input=2510000, today_output=850000,
                    top_model="Codex · 示例模型",today_calls=1624,today_human_min=82,today_ai_min=206,today_human_turns=42,today_ai_only_min=135,today_cache=145320000 },
                    team=new Team{total_members=18,active_members_20m=5,today_total_tokens=18450000,active_list=new [] {
                        new Teammate {display_name="青松",status_text="整理研究笔记",today_tokens=3360000,is_online=true},
                        new Teammate {display_name="小川",kind="agent",status_text="自动检查代码",today_tokens=1415000,is_online=true},
                        new Teammate {display_name="山岚",status_text="图表与可视化",today_tokens=358000}
                    }} };
                using (var pet = new Pet(delegate { return config; },delegate { return null; })){
                    pet.Apply(new Preferences {name="他山之石",skin="jade",updated_at="2026-01-01"});
                    pet.Render(data,"");
                    Check(pet.Find<TextBlock>("PetName").Text=="他山之石","user name kept");
                    pet.Apply(new Preferences {name="他山之石",skin="jade"});
                    pet.Render(data,"灵窗已同步  ·  14:25:36");
                    Check(pet.Find<TextBlock>("PetName").Text=="小玉","legacy default");
                    Check(pet.Find<TextBox>("Nick").MaxLength==14,"name limit");
                    Check(pet.Find<StackPanel>("Members").Children.Count==3,"team rows");
                    Check(pet.Find<TextBlock>("Total").Text=="3.36M","total excludes cache");
                    Preview(pet,"collapsed");
                    pet.Panel(true,false); Preview(pet,"usage");
                    pet.Find<Button>("Settings").RaiseEvent(new RoutedEventArgs(Button.ClickEvent));
                    Check(pet.Find<ScrollViewer>("MonitorScroll").Visibility==Visibility.Collapsed &&
                          pet.Find<StackPanel>("Prefs").Visibility==Visibility.Visible,"peer panel");
                    Preview(pet,"settings");
                    pet.Find<Button>("Fold").RaiseEvent(new RoutedEventArgs(Button.ClickEvent));
                    Check(pet.Find<Border>("Deck").Visibility==Visibility.Collapsed,"close");
                    var msg = new Message { id="msg_fixture", from_name="青松", title="图表确认",
                        body="周五的协作图表已更新。\n\n请核对图注里的单位，保留 **原始格式**。",ref_url="https://example.test/notes" };
                    data.inbox=new Inbox { unread_count=2,latest=msg };
                    pet.Render(data,"灵窗已同步  ·  14:25:36");
                    pet.Panel(true,false);
                    Check(pet.Find<TextBlock>("Letter").Text==msg.body && msg.CopyText().EndsWith(msg.body),"plain text and Markdown");
                    Check(pet.Find<TextBlock>("Badge").Text.Contains("青松"),"unread alert");
                    Preview(pet,"inbox");
                    pet.Render(null,"离线");
                    Check(pet.Find<TextBlock>("Letter").Text=="" && pet.Find<Border>("InboxCard").Visibility==Visibility.Collapsed,"clear stale inbox");
                    Check(pet.Find<TextBlock>("Total").Text=="—" && pet.Find<TextBlock>("TeamTotal").Text=="等待连接","clear stale usage");
                }
                Console.WriteLine("PASS: bridge, task detection, patches, 6 states, UTC+8 offline cache, WPF panels and team");
                return 0;
            } catch(Exception ex) {
                var error=ex as System.Net.WebException;
                if(error!=null) Console.Error.WriteLine(error.Status);
                Console.Error.WriteLine(args.Length > 0 ? ex.GetBaseException().GetType().Name : ex.ToString());
                return 1;
            }
        }
    }
}

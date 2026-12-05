// Client RFB (VNC) essenziale per catturare schermate, digitare e cliccare.
// Usa solo C# 5: lo compila Add-Type di Windows PowerShell 5.1.
using System;
using System.IO;
using System.Net.Sockets;
using System.Security.Cryptography;
using System.Drawing;
using System.Drawing.Imaging;
using System.Runtime.InteropServices;
using System.Text;
using System.Threading;
using System.Collections.Generic;

public class Vnc : IDisposable {
    TcpClient tcp;
    NetworkStream s;
    public int W, H;
    public string Nome;
    public string Versione;

    public Vnc(string host, int port, string password) {
        tcp = new TcpClient();
        tcp.Connect(host, port);
        tcp.NoDelay = true;
        tcp.ReceiveTimeout = 20000;
        tcp.SendTimeout = 20000;
        s = tcp.GetStream();
        Versione = Encoding.ASCII.GetString(Leggi(12)).Trim();
        if (!Versione.StartsWith("RFB ")) throw new Exception("Risposta non VNC: " + Versione);
        int major = int.Parse(Versione.Substring(4, 3));
        int minor = int.Parse(Versione.Substring(8, 3));
        int mio = (major > 3 || minor >= 8) ? 8 : (minor == 7 ? 7 : 3);
        Scrivi(Encoding.ASCII.GetBytes("RFB 003.00" + mio + "\n"));
        int tipo;
        if (mio == 3) {
            tipo = (int)U32();
            if (tipo == 0) throw new Exception("Il server rifiuta: " + Motivo());
        } else {
            int n = Leggi(1)[0];
            if (n == 0) throw new Exception("Il server rifiuta: " + Motivo());
            byte[] tipi = Leggi(n);
            bool haVnc = Array.IndexOf(tipi, (byte)2) >= 0;
            bool haNone = Array.IndexOf(tipi, (byte)1) >= 0;
            if (!string.IsNullOrEmpty(password) && haVnc) tipo = 2;
            else if (haNone) tipo = 1;
            else if (haVnc) tipo = 2;
            else throw new Exception("Tipi di sicurezza non supportati: " + BitConverter.ToString(tipi));
            Scrivi(new byte[] { (byte)tipo });
        }
        if (tipo == 2) {
            if (string.IsNullOrEmpty(password)) throw new Exception("Serve la password VNC");
            Scrivi(Des(Leggi(16), password));
        }
        if (tipo == 2 || mio == 8) {
            if (U32() != 0) throw new Exception("Autenticazione VNC fallita" + (mio == 8 ? ": " + Motivo() : ""));
        }
        Scrivi(new byte[] { 1 });            // ClientInit: sessione condivisa
        W = U16(); H = U16();
        Leggi(16);                            // formato dei pixel del server
        Nome = Encoding.UTF8.GetString(Leggi((int)U32()));
        // SetPixelFormat: 32 bit per pixel, 24 bit di colore, little endian, B G R X in memoria.
        byte[] pf = new byte[20];
        pf[4] = 32; pf[5] = 24; pf[6] = 0; pf[7] = 1;
        pf[9] = 255; pf[11] = 255; pf[13] = 255;
        pf[14] = 16; pf[15] = 8; pf[16] = 0;
        Scrivi(pf);
        // SetEncodings: imposta Raw (0) e DesktopSize (-223).
        byte[] enc = new byte[12];
        enc[0] = 2; enc[3] = 2;
        PutI32(enc, 4, 0);
        PutI32(enc, 8, -223);
        Scrivi(enc);
    }

    public Bitmap Foto() {
        byte[] buf = new byte[W * H * 4];
        Richiedi(false);
        bool primo = false;
        DateTime fine = DateTime.MaxValue;
        while (true) {
            if (primo) {
                // Dopo il primo aggiornamento, leggi anche quelli che arrivano entro mezzo secondo.
                if (!s.DataAvailable) {
                    if (DateTime.Now > fine) break;
                    Thread.Sleep(20);
                    continue;
                }
            }
            byte t = Leggi(1)[0];
            if (t == 0) {
                Leggi(1);
                int n = U16();
                bool nuovaMisura = false;
                for (int i = 0; i < n; i++) {
                    int x = U16(), y = U16(), w = U16(), h = U16();
                    int e = I32();
                    if (e == 0) {
                        byte[] dati = Leggi(w * h * 4);
                        if (nuovaMisura || x >= W || y >= H) continue;
                        int larg = Math.Min(w, W - x);
                        for (int r = 0; r < h && y + r < H; r++)
                            Buffer.BlockCopy(dati, r * w * 4, buf, ((y + r) * W + x) * 4, larg * 4);
                    } else if (e == -223) {
                        W = w; H = h; buf = new byte[W * H * 4]; nuovaMisura = true;
                    } else throw new Exception("Codifica inattesa " + e);
                }
                if (nuovaMisura) { primo = false; Richiedi(false); continue; }
                if (!primo) { primo = true; fine = DateTime.Now.AddMilliseconds(500); Richiedi(true); }
            } else if (t == 1) { Leggi(3); int n = U16(); Leggi(n * 6); }
            else if (t == 2) { }
            else if (t == 3) { Leggi(3); Leggi((int)U32()); }
            else throw new Exception("Messaggio inatteso " + t);
        }
        Bitmap bmp = new Bitmap(W, H, PixelFormat.Format32bppRgb);
        BitmapData bd = bmp.LockBits(new Rectangle(0, 0, W, H), ImageLockMode.WriteOnly, PixelFormat.Format32bppRgb);
        for (int r = 0; r < H; r++) Marshal.Copy(buf, r * W * 4, IntPtr.Add(bd.Scan0, r * bd.Stride), W * 4);
        bmp.UnlockBits(bd);
        return bmp;
    }

    void Richiedi(bool incrementale) {
        byte[] m = new byte[10];
        m[0] = 3; m[1] = (byte)(incrementale ? 1 : 0);
        PutU16(m, 6, W); PutU16(m, 8, H);
        Scrivi(m);
    }

    public void Tasto(uint keysym, bool giu) {
        byte[] m = new byte[8];
        m[0] = 4; m[1] = (byte)(giu ? 1 : 0);
        PutI32(m, 4, (int)keysym);
        Scrivi(m);
    }

    void Premi(uint keysym, int pausa) {
        Tasto(keysym, true); Thread.Sleep(pausa);
        Tasto(keysym, false); Thread.Sleep(pausa);
    }

    public void Clic(int x, int y, int pulsante) {
        int maschera = 1 << (pulsante - 1);
        Puntatore(x, y, 0); Thread.Sleep(80);
        Puntatore(x, y, maschera); Thread.Sleep(80);
        Puntatore(x, y, 0); Thread.Sleep(150);
    }

    public void Puntatore(int x, int y, int maschera) {
        byte[] m = new byte[6];
        m[0] = 5; m[1] = (byte)maschera;
        PutU16(m, 2, x); PutU16(m, 4, y);
        Scrivi(m);
    }

    const string Maiuscoli = "~!@#$%^&*()_+{}|:\"<>?";
    static readonly Dictionary<string, uint> Nomi = new Dictionary<string, uint>(StringComparer.OrdinalIgnoreCase) {
        {"enter", 0xff0d}, {"tab", 0xff09}, {"esc", 0xff1b}, {"bs", 0xff08}, {"del", 0xffff},
        {"home", 0xff50}, {"end", 0xff57}, {"pgup", 0xff55}, {"pgdn", 0xff56}, {"ins", 0xff63},
        {"up", 0xff52}, {"down", 0xff54}, {"left", 0xff51}, {"right", 0xff53}, {"space", 0x20},
        {"lt", 0x3c}, {"gt", 0x3e}, {"plus", 0x2b},
        {"shift", 0xffe1}, {"ctrl", 0xffe3}, {"alt", 0xffe9}, {"super", 0xffeb}
    };

    static bool Chiave(string nome, out uint k) {
        if (Nomi.TryGetValue(nome, out k)) return true;
        int n;
        if (nome.Length >= 2 && (nome[0] == 'f' || nome[0] == 'F') && int.TryParse(nome.Substring(1), out n) && n >= 1 && n <= 12) {
            k = (uint)(0xffbe + n - 1); return true;
        }
        if (nome.Length == 1 && nome[0] >= 0x20 && nome[0] < 0x7f) { k = char.ToLowerInvariant(nome[0]); return true; }
        return false;
    }

    // Testo con token: <enter> <tab> <esc> <f1>..<f12> <up> ... <ctrl+alt+f2> <wait> <wait5> <parola-vm>
    public void Digita(string testo, int pausa) {
        int i = 0;
        while (i < testo.Length) {
            char c = testo[i];
            if (c == '<') {
                int j = testo.IndexOf('>', i);
                if (j > i + 1 && Token(testo.Substring(i + 1, j - i - 1), pausa)) { i = j + 1; continue; }
            }
            Carattere(c, pausa);
            i++;
        }
        Thread.Sleep(300);
    }

    bool Token(string tok, int pausa) {
        if (tok.StartsWith("wait", StringComparison.OrdinalIgnoreCase)) {
            int sec = 1;
            if (tok.Length > 4 && !int.TryParse(tok.Substring(4), out sec)) return false;
            Thread.Sleep(sec * 1000);
            return true;
        }
        if (tok.Equals("parola-vm", StringComparison.OrdinalIgnoreCase)) {
            string file = Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.UserProfile), ".tumasos\\vm-password.txt");
            foreach (char c in File.ReadAllText(file).Trim()) Carattere(c, pausa);
            return true;
        }
        string[] parti = tok.Split('+');
        uint[] chiavi = new uint[parti.Length];
        for (int p = 0; p < parti.Length; p++) if (!Chiave(parti[p], out chiavi[p])) return false;
        for (int p = 0; p < chiavi.Length - 1; p++) { Tasto(chiavi[p], true); Thread.Sleep(pausa); }
        Premi(chiavi[chiavi.Length - 1], pausa);
        for (int p = chiavi.Length - 2; p >= 0; p--) { Tasto(chiavi[p], false); Thread.Sleep(pausa); }
        return true;
    }

    void Carattere(char c, int pausa) {
        if (c == '\n') { Premi(0xff0d, pausa); return; }
        if (c < 0x20 || c >= 0x7f) throw new Exception("Carattere non ASCII: " + (int)c);
        bool maiuscolo = (c >= 'A' && c <= 'Z') || Maiuscoli.IndexOf(c) >= 0;
        if (maiuscolo) { Tasto(0xffe1, true); Thread.Sleep(pausa); }
        Premi(c, pausa);
        if (maiuscolo) { Tasto(0xffe1, false); Thread.Sleep(pausa); }
    }

    static byte[] Des(byte[] sfida, string password) {
        byte[] k = new byte[8];
        byte[] p = Encoding.ASCII.GetBytes(password);
        for (int i = 0; i < 8 && i < p.Length; i++) {
            byte b = p[i], r = 0;
            for (int j = 0; j < 8; j++) if ((b & (1 << j)) != 0) r |= (byte)(1 << (7 - j));
            k[i] = r;
        }
        using (DES des = DES.Create()) {
            des.Mode = CipherMode.ECB;
            des.Padding = PaddingMode.None;
            using (ICryptoTransform t = des.CreateEncryptor(k, new byte[8])) return t.TransformFinalBlock(sfida, 0, 16);
        }
    }

    string Motivo() { return Encoding.UTF8.GetString(Leggi((int)U32())); }
    byte[] Leggi(int n) {
        byte[] b = new byte[n];
        int o = 0;
        while (o < n) {
            int r = s.Read(b, o, n - o);
            if (r <= 0) throw new IOException("Connessione VNC chiusa");
            o += r;
        }
        return b;
    }
    void Scrivi(byte[] b) { s.Write(b, 0, b.Length); }
    uint U32() { byte[] b = Leggi(4); return (uint)(b[0] << 24 | b[1] << 16 | b[2] << 8 | b[3]); }
    int I32() { return (int)U32(); }
    int U16() { byte[] b = Leggi(2); return b[0] << 8 | b[1]; }
    static void PutU16(byte[] b, int o, int v) { b[o] = (byte)(v >> 8); b[o + 1] = (byte)v; }
    static void PutI32(byte[] b, int o, int v) { b[o] = (byte)(v >> 24); b[o + 1] = (byte)(v >> 16); b[o + 2] = (byte)(v >> 8); b[o + 3] = (byte)v; }

    public void Dispose() {
        try { if (s != null) s.Dispose(); } catch { }
        try { if (tcp != null) tcp.Close(); } catch { }
    }
}

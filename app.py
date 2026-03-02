from flask import Flask, request, jsonify
import subprocess, os, json, requests, tempfile, shutil
 
app = Flask(__name__)
 
def url_indir(url, dosya_yolu):
    r = requests.get(url, stream=True, timeout=30)
    with open(dosya_yolu, 'wb') as f:
        for parca in r.iter_content(chunk_size=8192):
            f.write(parca)
 
@app.route('/saglik', methods=['GET'])
def saglik():
    return jsonify({'durum': 'calisiyor'})
 
@app.route('/montaj', methods=['POST'])
def montaj_yap():
    try:
        veri = request.get_json()
        sahneler = veri.get('sahneler', [])
        muzik_url = veri.get('muzik_url', '')
        video_kimlik = veri.get('video_kimlik', 'video')
 
        gec_klas = tempfile.mkdtemp()
 
        klipler = []
        for sahne in sahneler:
            n = sahne['sahne_no']
            gorsel_yol = os.path.join(gec_klas, f'gorsel_{n:02d}.jpg')
            ses_yol = os.path.join(gec_klas, f'ses_{n:02d}.mp3')
            klip_yol = os.path.join(gec_klas, f'klip_{n:02d}.mp4')
 
            url_indir(sahne['gorsel_url'], gorsel_yol)
            url_indir(sahne['ses_url'], ses_yol)
 
            sure = sahne.get('sure_sn', 45)
            komut = [
                'ffmpeg', '-y',
                '-loop', '1', '-i', gorsel_yol,
                '-i', ses_yol,
                '-vf', 'scale=1920:1080:force_original_aspect_ratio=decrease,pad=1920:1080:(ow-iw)/2:(oh-ih)/2',
                '-c:v', 'libx264', '-tune', 'stillimage', '-preset', 'fast',
                '-c:a', 'aac', '-b:a', '128k',
                '-shortest', '-t', str(sure),
                klip_yol
            ]
            subprocess.run(komut, check=True, capture_output=True)
            klipler.append(klip_yol)
 
        liste_dosyasi = os.path.join(gec_klas, 'liste.txt')
        with open(liste_dosyasi, 'w') as f:
            for klip in klipler:
                f.write(f"file '{klip}'\n")
 
        ham_video = os.path.join(gec_klas, 'ham.mp4')
        subprocess.run([
            'ffmpeg', '-y', '-f', 'concat', '-safe', '0',
            '-i', liste_dosyasi, '-c', 'copy', ham_video
        ], check=True, capture_output=True)
 
        if muzik_url:
            muzik_yol = os.path.join(gec_klas, 'muzik.mp3')
            url_indir(muzik_url, muzik_yol)
            final_video = os.path.join(gec_klas, 'final.mp4')
            subprocess.run([
                'ffmpeg', '-y',
                '-i', ham_video, '-i', muzik_yol,
                '-filter_complex', '[1:a]volume=0.18[muzik];[0:a][muzik]amix=inputs=2:duration=first[ses_cikti]',
                '-map', '0:v', '-map', '[ses_cikti]',
                '-c:v', 'copy', '-c:a', 'aac', '-b:a', '192k',
                final_video
            ], check=True, capture_output=True)
        else:
            final_video = ham_video
 
        with open(final_video, 'rb') as f:
            video_bayt = f.read()
 
        shutil.rmtree(gec_klas, ignore_errors=True)
 
        from flask import send_file
        import io
        return send_file(
            io.BytesIO(video_bayt),
            mimetype='video/mp4',
            as_attachment=True,
            download_name=f'{video_kimlik}.mp4'
        )
 
    except Exception as hata:
        return jsonify({'hata': str(hata)}), 500
 
if __name__ == '__main__':
    port = int(os.environ.get('PORT', 8080))
    app.run(host='0.0.0.0', port=port, debug=False)
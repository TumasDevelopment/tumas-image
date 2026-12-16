#!/bin/bash
# Eseguire dalla cartella del repository con bash scripts/inventario-codec.sh.
# Lo script controlla i codec del sistema in sola lettura.

codec_vero() {
    local libreria=${TUMAS_OPENH264_LIB:-/var/lib/tumas/openh264/lib64/libopenh264.so.8}
    if [[ -f $libreria ]] ||
        { command -v rpm >/dev/null 2>&1 && rpm -q openh264 >/dev/null 2>&1; }; then
        return 0
    fi
    return 1
}

printf '== Versione ==\n'
if [[ -r /etc/os-release ]]; then
    while IFS= read -r riga; do
        case $riga in
            PRETTY_NAME=*|VERSION_ID=*) printf '%s\n' "$riga" ;;
        esac
    done < /etc/os-release
else
    printf '/etc/os-release non leggibile.\n'
fi

printf '\n== Pacchetti dei codec ==\n'
if ! command -v rpm >/dev/null 2>&1; then
    printf 'rpm non disponibile.\n'
elif pacchetti=$(rpm -qa); then
    nomi='ffmpeg|libavcodec|gstreamer[0-9]*|gstreamer1-plugin-openh264|gst-plugins|gst-libav|(lib)?dav1d|fdk-aac|faad2|lame|flac|opus|(lib)?(vorbis|theora|vpx|aom)|svt-av1|libva|intel-media|intel-mediasdk|openh264|noopenh264|mozilla-openh264'
    while IFS= read -r riga; do
        if [[ $riga =~ ^($nomi)(-|$) ]]; then
            printf '%s\n' "$riga"
        fi
    done <<< "$pacchetti"
else
    printf 'Impossibile leggere i pacchetti con rpm.\n'
fi

printf '\n== Decodificatori di ffmpeg ==\n'
if ! command -v ffmpeg >/dev/null 2>&1; then
    printf 'ffmpeg non disponibile.\n'
elif decodificatori=$(ffmpeg -hide_banner -decoders); then
    for codec in h264 hevc av1 vp8 vp9 mpeg2video mpeg4 aac mp3 opus vorbis flac ac3; do
        if [[ $decodificatori =~ (^|$'\n')[[:blank:]]*[VAS][A-Z.]{5}[[:blank:]]+$codec([[:blank:]]|$'\n'|$) ]]; then
            printf '%s: presente\n' "$codec"
        elif [[ $codec = h264 &&
            $decodificatori =~ (^|$'\n')[[:blank:]]*[VAS][A-Z.]{5}[[:blank:]]+libopenh264([[:blank:]]|$'\n'|$) ]]; then
            if codec_vero; then
                printf 'h264: presente\n'
            else
                printf 'h264: solo segnaposto (non riproduce)\n'
            fi
        else
            printf '%s: non trovato\n' "$codec"
        fi
    done
else
    printf 'Impossibile leggere i decodificatori di ffmpeg.\n'
fi

printf '\n== Decodificatori di GStreamer ==\n'
if ! command -v gst-inspect-1.0 >/dev/null 2>&1; then
    printf 'gst-inspect-1.0 non disponibile.\n'
elif funzionalita=$(
    # La scansione può leggere i plugin senza creare una cache su disco.
    export GST_REGISTRY_1_0=/dev/null/registry
    LC_ALL=C gst-inspect-1.0 --list-features 2>/dev/null ||
        LC_ALL=C gst-inspect-1.0 --list-plugins 2>/dev/null ||
        LC_ALL=C gst-inspect-1.0 2>/dev/null
); then
    voce='^[^:]+:[[:blank:]]*([^:]+):[[:blank:]]*(.*)$'
    for codec in h264 h265 av1 vp8 vp9 mpeg2 aac mp3 opus vorbis flac; do
        case $codec in
            h264) nome='h\.?264|avc|(open|va)h264dec' ;;
            h265) nome='h\.?265|hevc|vah265dec' ;;
            aac) nome='aac|fdkaacdec' ;;
            mp3) nome='mp3|mpg123' ;;
            *) nome=$codec ;;
        esac
        righe_trovate=()
        solo_openh264=1
        while IFS= read -r riga; do
            if [[ ${riga,,} =~ $voce ]]; then
                elemento=${BASH_REMATCH[1]}
                descrizione=${BASH_REMATCH[2]}
                if [[ $elemento = *dec* || $descrizione =~ (^|[^a-z])decoder([^a-z]|$) ]] &&
                    [[ "$elemento $descrizione" =~ (^|[^[:alnum:]])($nome) ]]; then
                    righe_trovate+=("$codec: $riga")
                    if [[ ! $elemento =~ ^openh264dec[[:blank:]]*$ ]]; then
                        solo_openh264=0
                    fi
                fi
            fi
        done <<< "$funzionalita"
        if (( ${#righe_trovate[@]} == 0 )); then
            printf '%s: non trovato\n' "$codec"
        elif [[ $codec = h264 && $solo_openh264 = 1 ]] && ! codec_vero; then
            printf 'h264: solo segnaposto (non riproduce)\n'
        else
            printf '%s\n' "${righe_trovate[@]}"
        fi
    done
else
    printf 'Impossibile leggere i decodificatori di GStreamer.\n'
fi

printf '\n== Accelerazione video (vainfo) ==\n'
if ! command -v vainfo >/dev/null 2>&1; then
    printf 'vainfo non disponibile.\n'
elif ! vainfo; then
    printf 'vainfo non è riuscito a controllare l’accelerazione video.\n'
fi

printf '\n== Firefox e mozilla-openh264 ==\n'
if ! command -v rpm >/dev/null 2>&1; then
    printf 'rpm non disponibile.\n'
elif rpm -q mozilla-openh264 >/dev/null 2>&1; then
    printf 'mozilla-openh264: installato\n'
else
    printf 'mozilla-openh264: non installato\n'
fi

exit 0

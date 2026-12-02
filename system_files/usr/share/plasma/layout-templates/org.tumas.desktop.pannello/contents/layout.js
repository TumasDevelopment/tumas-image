// Pannello di Tumas OS: menu Start e applicazioni al centro, area di notifica,
// orologio e "Mostra il desktop" a destra. Lo usano i temi globali di Tumas OS
// ed è disponibile anche in "Aggiungi pannello".
// Basato sul pannello predefinito di Plasma (plasma-desktop, LGPL-2.0-or-later).

var panel = new Panel
var panelScreen = panel.screen

// Stessa altezza del pannello predefinito di Plasma (un numero pari).
panel.height = 2 * Math.ceil(gridUnit * 2.5 / 2)

// Su schermi molto larghi il pannello resta largo al massimo come un 21:9.
const maximumAspectRatio = 21/9;
if (panel.formFactor === "horizontal") {
    const geo = screenGeometry(panelScreen);
    const maximumWidth = Math.ceil(geo.height * maximumAspectRatio);

    if (geo.width > maximumWidth) {
        panel.alignment = "center";
        panel.minimumLength = maximumWidth;
        panel.maximumLength = maximumWidth;
    }
}

// Due spaziatori flessibili tengono al centro il menu Start e le applicazioni.
function spaziatore() {
    var spazio = panel.addWidget("org.kde.plasma.panelspacer");
    spazio.currentConfigGroup = ["General"];
    spazio.writeConfig("expanding", true);
}

spaziatore();

// Menu Start (Meta e Alt+F1 lo aprono già, come nel pannello predefinito).
panel.addWidget("org.kde.plasma.kickoff");

// Le applicazioni non devono occupare tutto lo spazio libero (fill è true di
// default): così lo lasciano agli spaziatori e il gruppo resta al centro anche
// quando si aprono altre finestre.
var applicazioni = panel.addWidget("org.kde.plasma.icontasks");
applicazioni.currentConfigGroup = ["General"];
applicazioni.writeConfig("fill", false);

spaziatore();

// Metodo di inserimento (kimpanel) per le lingue che di solito ne usano uno,
// come nel pannello predefinito di Plasma.
var langIds = ["as", "bn", "bo", "brx", "doi", "gu", "hi", "ja", "kn", "ko",
               "kok", "ks", "lep", "mai", "ml", "mni", "mr", "ne", "or", "pa",
               "sa", "sat", "sd", "si", "ta", "te", "th", "ur", "vi",
               "zh_CN", "zh_TW"];

if (langIds.indexOf(languageId) != -1) {
    panel.addWidget("org.kde.plasma.kimpanel");
}

panel.addWidget("org.kde.plasma.systemtray");
panel.addWidget("org.kde.plasma.digitalclock");
panel.addWidget("org.kde.plasma.showdesktop");

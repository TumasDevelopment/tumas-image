/*
   Tumas OS: icona del menu Start nei pannelli già esistenti.

   Con generic-logos l'icona generica "start-here" è un segnaposto (un hot dog),
   e quella di Fedora non va mostrata. Questo script le sostituisce con il logo
   di Tumas OS. Plasma lo esegue una sola volta per utente; le icone scelte
   dall'utente restano come sono.
*/

var vecchieIcone = ["start-here", "start-here-kde-fedora"];
var menuStart = ["org.kde.plasma.kickoff", "org.kde.plasma.kicker", "org.kde.plasma.kickerdash"];

var pannelli = panelIds;
for (var i = 0; i < pannelli.length; ++i) {
    var pannello = panelById(pannelli[i]);
    if (!pannello) continue;
    var elementi = pannello.widgetIds;
    for (var j = 0; j < elementi.length; ++j) {
        var elemento = pannello.widgetById(elementi[j]);
        if (!elemento || menuStart.indexOf(elemento.type) == -1) continue;
        elemento.currentConfigGroup = ["General"];
        if (vecchieIcone.indexOf(elemento.readConfig("icon", "")) != -1) {
            elemento.writeConfig("icon", "tumas-os");
        }
    }
}

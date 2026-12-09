// Layout per i nuovi utenti di Tumas OS: un pannello in basso, fluttuante e
// centrato, con sole icone e una lunghezza che si adatta al contenuto.

var panel = new Panel
panel.location = "bottom"
panel.floating = true
panel.alignment = "center"
panel.lengthMode = "fit"
panel.height = 2 * Math.ceil(gridUnit * 2.5 / 2)

var kickoff = panel.addWidget("org.kde.plasma.kickoff")
kickoff.currentConfigGroup = ["General"]
kickoff.writeConfig("icon", "tumas-os")
panel.addWidget("org.kde.plasma.icontasks")
panel.addWidget("org.kde.plasma.marginsseparator")
var langIds = ["as", "bn", "bo", "brx", "doi", "gu", "hi", "ja", "kn", "ko", "kok", "ks", "lep", "mai", "ml", "mni", "mr", "ne", "or", "pa", "sa", "sat", "sd", "si", "ta", "te", "th", "ur", "vi", "zh_CN", "zh_TW"]
if (langIds.indexOf(languageId) != -1) {
    panel.addWidget("org.kde.plasma.kimpanel")
}
panel.addWidget("org.kde.plasma.systemtray")
panel.addWidget("org.kde.plasma.digitalclock")

var desks = desktopsForActivity(currentActivity())
for (var i = 0; i < desks.length; i++) {
    desks[i].wallpaperPlugin = "org.kde.image"
}

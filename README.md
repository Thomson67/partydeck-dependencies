# Dépendances de PartyDeck

Ce dépôt conserve les versions utilisées par PartyDeck pour Batocera. Les paquets et leurs notices sont disponibles dans les [Releases](https://github.com/Thomson67/partydeck-dependencies/releases). Le catalogue indique la provenance et l’empreinte SHA-256 de chaque fichier.

## Mettre un paquet à jour

1. Créez une nouvelle entrée dans `catalogue.json` avec un nouveau tag, l’URL de la version amont, sa taille en octets et son SHA-256. Gardez les entrées précédentes pour les installations existantes.
2. Joignez les notices de cette version et, pour les paquets qui en ont besoin, les sources correspondantes. Pour HKMultiplayer, vérifiez aussi la sélection des fichiers et l’empreinte du ZIP filtré.
3. Après la fusion sur `main`, suivez la publication dans [Actions](https://github.com/Thomson67/partydeck-dependencies/actions). Un fichier dont l’empreinte diffère interrompt la publication. Chaque release contient un fichier `SHA256SUMS`.
4. Testez la nouvelle version avec le profil Batocera, puis mettez à jour l’entrée correspondante du catalogue PartyDeck. Les installations qui utilisent l’ancienne version peuvent toujours télécharger son archive.

## Dépendances téléchargées chez l’auteur

Le [manifeste de DyingLightScePad 4.0](externes/DyingLightScePad-4.0.json) décrit le mod DualSense de [WujekFoliarz](https://github.com/WujekFoliarz/Dying-Light-1-DUALSENSE-MOD) pour le premier Dying Light. Son champ `resource` correspond à l’entrée du catalogue de PartyDeck pour Batocera. Il indique l’URL, la taille et l’empreinte SHA-256 du ZIP officiel. Les empreintes des fichiers internes sont celles de la version d’origine, avant adaptation des réglages Bluetooth.

Le lanceur vérifie l’archive et la garde en cache. Pour préparer le jeu hors ligne depuis une installation de PartyDeck compatible, exécutez cette commande une fois avec Internet.

```bash
/userdata/system/windows-party/windows-party dependances preparer dying-light
```

Les manifestes du dossier `externes/` restent séparés de `catalogue.json` pour éviter la republication automatique des archives concernées.

# Dépendances de PartyDeck

Ce dépôt conserve les versions utilisées par PartyDeck pour Batocera. Les paquets et leurs notices sont disponibles dans les [Releases](https://github.com/Thomson67/partydeck-dependencies/releases). Le catalogue indique la provenance et l’empreinte SHA-256 de chaque fichier.

## Mettre un paquet à jour

1. Créez une nouvelle entrée dans `catalogue.json` avec un nouveau tag, l’URL de la version amont, sa taille en octets et son SHA-256. Gardez les entrées précédentes pour les installations existantes.
2. Joignez les notices de cette version et, pour les paquets qui en ont besoin, les sources correspondantes. Pour HKMultiplayer, vérifiez aussi la sélection des fichiers et l’empreinte du ZIP filtré.
3. Après la fusion sur `main`, suivez la publication dans [Actions](https://github.com/Thomson67/partydeck-dependencies/actions). Un fichier dont l’empreinte diffère interrompt la publication. Chaque release contient un fichier `SHA256SUMS`.
4. Testez la nouvelle version avec le profil Batocera, puis mettez à jour l’entrée correspondante du catalogue PartyDeck. Les installations qui utilisent l’ancienne version peuvent toujours télécharger son archive.

## Dying Light 1 · DualSense

[WujekFoliarz](https://github.com/WujekFoliarz/Dying-Light-1-DUALSENSE-MOD) a créé **Dying Light 1 DualSense Mod**. PartyDeck redistribue la [version 4.0](https://github.com/Thomson67/partydeck-dependencies/releases/tag/DyingLightScePad-v4.0) avec son accord. L’archive est identique au ZIP de l’auteur. La publication comprend les [crédits et notices](notices/DyingLightScePad-4.0-CREDITS.txt) et les sommes SHA-256.

Le [manifeste](externes/DyingLightScePad-4.0.json) indique les adresses du miroir et de la source, ainsi que les empreintes des fichiers avant adaptation des réglages Bluetooth. Pour mettre le mod en cache avant de jouer hors ligne, lancez cette commande depuis une installation compatible connectée à Internet.

```bash
/userdata/system/windows-party/windows-party dependances preparer dying-light
```

## Black Ops III

- [ezz BOIII 3.1.0](https://github.com/Thomson67/partydeck-dependencies/releases/tag/ezz-boiii-v3.1.0) reprend le client publié par [Ezz-lol](https://github.com/Ezz-lol/boiii-free/releases/tag/v3.1.0), sa licence et les sources de la version correspondante avec ses sous-modules.
- [BO3 Local Splitscreen 2.8.0](https://github.com/Thomson67/partydeck-dependencies/releases/tag/BO3-Local-Splitscreen-v2.8.0) est le mod de [LocalPlayer123](https://github.com/LocalPlayer123/BO3-4-Player-Local-Splitscreen-on-PC) publié sur [Nexus Mods](https://www.nexusmods.com/callofdutyblackops3/mods/53) par MaxiMods11. PartyDeck redistribue le ZIP d’origine avec autorisation. Voir les [crédits](notices/BO3-Local-Splitscreen-2.8.0-CREDITS.md).

- [PartyDeck BO3 LAN 1.0.0](https://github.com/Thomson67/partydeck-dependencies/releases/tag/PartyDeck-BO3-LAN-v1.0.0) regroupe les deux modules de la [référence BO3 LAN](https://github.com/Thomson67/partydeck-batocera/tree/bo3-lan-1d02f1b). Le module 3+1 est une adaptation de Local Splitscreen 2.8.0 publiée avec autorisation. Le module 2+2 utilise la gestion native de BOIII. Le ZIP contient les sources des changements PartyDeck, les instructions de compilation et les [crédits et licences](notices/PartyDeck-BO3-LAN-1.0.0-NOTICES.txt). L’archive originale de Local Splitscreen reste distincte.

Ces paquets ne contiennent ni le jeu, ni ses packs de langue, ni les sauvegardes des joueurs.

### Compatibilité Steam pour Wine-Proton

Le [manifeste du composant Steam pour BO3](externes/BO3-Steam-legacycompat-1792618285.json) référence la version `1792618285` du paquet Steam Linux `bins_misc_ubuntu12`. Il indique les deux adresses de téléchargement chez Valve, les tailles et les empreintes SHA-256 du paquet et du seul fichier utilisé, `legacycompat/SteamService.exe`.

PartyDeck emporte une copie du manifeste. Si la bottle privée de J1, Steam Linux, le runner sélectionné et la copie locale ne fournissent pas déjà le composant, PartyDeck télécharge le paquet directement auprès de Valve. Il vérifie le paquet et le fichier extrait avant de le mettre en cache. Aucun autre runner n’est nécessaire.

Le client et ses composants restent hébergés chez Valve. Ce dépôt conserve uniquement le manifeste de cette dépendance externe. Voir l’[accord de souscription Steam](https://store.steampowered.com/subscriber_agreement/?l=french) et le [script Proton de Valve](https://github.com/ValveSoftware/Proton/blob/proton_11.0/proton#L1114-L1123).

Pour une mise à jour, créez un nouveau manifeste versionné après contrôle du [manifeste Steam Linux](https://client-update.steamstatic.com/steam_client_ubuntu12), des deux téléchargements et du fichier extrait. Reportez ce manifeste à l’identique dans `scripts/partydeck-bo3-steam.json` et mettez à jour son empreinte dans `scripts/partydeck_bo3.py` sur la branche de test de PartyDeck.

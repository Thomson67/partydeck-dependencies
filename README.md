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

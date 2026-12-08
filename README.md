# DiskGrove

A Windows disk-usage explorer. Browse a visual map of files and folders by size and see the largest entries at a glance.

![DiskGrove showing a sample folder map](docs/preview.png)

## Download

Get the installer or portable executable from [Releases](../../releases/latest). The installer can add **Open in DiskGrove** to File Explorer. In Windows 11, look under **Show more options**.

## Run from source

```powershell
python -m pip install -r requirements.txt
python app.py
```

Choose a folder or pass its path as the first argument. Double-click a folder tile to explore it. The scan reads file metadata, shows logical file sizes and skips symlinks and junctions.

# 1. Získanie názvu súboru
$inputFile = $args[0]
if (-not $inputFile) { Write-Host "Použitie: .\converter.ps1 vstup.txt"; exit }

# 2. Načítanie textu a odstránenie bielych znakov (medzier, entrov)
$hexString = (Get-Content -Path $inputFile -Raw).Replace(" ", "").Replace("`n", "").Replace("`r", "").Trim()

# 3. Kontrola dĺžky (musí byť párna, keďže 2 znaky = 1 bajt)
if ($hexString.Length % 2 -ne 0) {
	Write-Host "Chyba: Nepárny počet znakov v hex reťazci!"
	exit
}

# 4. Prevod dvojíc znakov na bajty
$byteValues = for ($i = 0; $i -lt $hexString.Length; $i += 2) {
	[System.Convert]::ToByte($hexString.Substring($i, 2), 16)
}

# 5. Zápis do binárneho súboru out.bin (kompatibilný s Digital ROM)
Set-Content -Path "out.bin" -Value ([byte[]]$byteValues) -Encoding Byte

Write-Host "Hotovo! Súbor out.bin bol vytvorený a obsahuje $($byteValues.Count) bajtov."

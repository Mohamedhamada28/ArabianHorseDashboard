export function decimalPlaces() {
  const stored = typeof localStorage === "undefined" ? null : localStorage.getItem("research-decimals");
  return stored === "4" ? 4 : stored === "6" ? 6 : 2;
}

export function displayPercent(value:number) {
  const digits=decimalPlaces();
  const unit=10**-digits;
  if(value>0 && value<unit/100) return "<"+unit.toFixed(digits)+"%";
  return (value*100).toLocaleString("en",{minimumFractionDigits:digits,maximumFractionDigits:digits})+"%";
}

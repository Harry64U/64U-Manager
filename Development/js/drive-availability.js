// SPDX-License-Identifier: GPL-2.0-or-later
// Reservations are not presence reports. Never infer a missing drive from
// a timeout, an empty disk label, a failed status read or a recovery marker.
export const unassigned='No Drive Assigned', unavailable='Drive Not Available';
const absent=new Map();
export const absentMessage=text=>/(?:device|drive) (?:not (?:present|detected|found|available)|absent|disconnected|powered off)|no device present|error 5 during (open|select)\b|error 128 during read\b/i.test(text);
export function noteAbsence(number,drive,detail) {
  if (drive && absentMessage(detail)) absent.set(String(number),{model:drive.model,detail});
}
export function clearAbsence(number) { absent.delete(String(number)); }
export function unavailableReason(number,drive,state) {
  if (!drive) return '';
  const report=state?.drives?.[number] ?? state?.devices?.[number] ?? (Number(state?.device)===Number(number)?state:null);
  const previous=absent.get(String(number));
  for (const item of [report,drive]) {
    if (item===false || ['available','connected','detected','online','powered','present'].some(key=>item?.[key]===false))
      return 'Drive '+number+' · Drive not available.';
  }
  if (report?.detected===true || report?.available===true || report?.ready===true || drive.detected===true || drive.ready===true) {
    clearAbsence(number);
    return '';
  }
  return previous?.model===drive.model ? previous.detail : '';
}
export const suitable=drive=>/^Commodore (1541(-II)?|1571|1581)$/.test(drive?.model);
export function mediaAvailability(assignments,state,selection) {
  const drives=Object.entries(assignments).filter(([,d])=>suitable(d));
  if (drives.length<selection.length || selection.some(n=>!suitable(assignments[n]))) return unassigned;
  if (drives.filter(([n,d])=>!unavailableReason(n,d,state)).length<selection.length ||
      selection.some(n=>unavailableReason(n,assignments[n],state))) return unavailable;
  return new Set(selection).size===selection.length?'':'Select a Different Destination';
}
export function mountAvailability(drives,run) {
  if (drives.some(d=>d.compatible)) return '';
  return drives.some(d=>!d.enabled && !d.reserved && d.suitable!==false &&
    (!run || d.number>=8 && d.number<=11))?unavailable:unassigned;
}

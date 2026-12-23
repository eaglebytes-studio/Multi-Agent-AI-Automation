import { createElement } from 'react';
import HomeProjects from './HomeProjects';
import InitialSeoPage from './InitialSeoPage';

const VOID_ELEMENTS = new Set([
  'area', 'base', 'br', 'col', 'embed', 'hr', 'img', 'input', 'link', 'meta',
  'param', 'source', 'track', 'wbr'
]);

const ELEMENT_NAMES = {
  clippath: 'clipPath',
  foreignobject: 'foreignObject',
  lineargradient: 'linearGradient',
  radialgradient: 'radialGradient',
  textpath: 'textPath'
};

const ATTRIBUTE_NAMES = {
  acceptcharset: 'acceptCharset',
  allowfullscreen: 'allowFullScreen',
  autocomplete: 'autoComplete',
  autofocus: 'autoFocus',
  cellpadding: 'cellPadding',
  cellspacing: 'cellSpacing',
  class: 'className',
  colspan: 'colSpan',
  contenteditable: 'contentEditable',
  crossorigin: 'crossOrigin',
  datetime: 'dateTime',
  for: 'htmlFor',
  formnovalidate: 'formNoValidate',
  'http-equiv': 'httpEquiv',
  maxlength: 'maxLength',
  minlength: 'minLength',
  novalidate: 'noValidate',
  playsinline: 'playsInline',
  readonly: 'readOnly',
  referrerpolicy: 'referrerPolicy',
  rowspan: 'rowSpan',
  srcdoc: 'srcDoc',
  srcset: 'srcSet',
  tabindex: 'tabIndex',
  usemap: 'useMap',
  viewbox: 'viewBox',
  preserveaspectratio: 'preserveAspectRatio',
  'clip-path': 'clipPath',
  'clip-rule': 'clipRule',
  'fill-opacity': 'fillOpacity',
  'fill-rule': 'fillRule',
  'font-family': 'fontFamily',
  'font-size': 'fontSize',
  'font-weight': 'fontWeight',
  'marker-end': 'markerEnd',
  'stroke-dasharray': 'strokeDasharray',
  'stroke-dashoffset': 'strokeDashoffset',
  'stroke-linecap': 'strokeLinecap',
  'stroke-linejoin': 'strokeLinejoin',
  'stroke-miterlimit': 'strokeMiterlimit',
  'stroke-opacity': 'strokeOpacity',
  'stroke-width': 'strokeWidth',
  'stop-color': 'stopColor',
  'stop-opacity': 'stopOpacity',
  'text-anchor': 'textAnchor',
  'xlink:href': 'xlinkHref',
  'xml:space': 'xmlSpace'
};

const BOOLEAN_ATTRIBUTES = new Set([
  'allowfullscreen', 'async', 'autofocus', 'autoplay', 'checked', 'controls',
  'default', 'defer', 'disabled', 'formnovalidate', 'hidden', 'ismap', 'loop',
  'multiple', 'muted', 'nomodule', 'novalidate', 'open', 'playsinline',
  'readonly', 'required', 'reversed', 'selected'
]);

function parseStyle(value) {
  return Object.fromEntries(
    value.split(';').flatMap((declaration) => {
      const separator = declaration.indexOf(':');
      if (separator < 0) return [];
      const property = declaration.slice(0, separator).trim();
      const styleValue = declaration.slice(separator + 1).trim();
      if (!property || !styleValue) return [];
      const name = property.startsWith('--')
        ? property
        : property.replace(/-([a-z])/g, (_, letter) => letter.toUpperCase());
      return [[name, styleValue]];
    })
  );
}

function createProps(node, key) {
  const props = { key };
  for (const [attribute, rawValue] of Object.entries(node.attrs || {})) {
    if (/^on/i.test(attribute)) continue;
    const name = ATTRIBUTE_NAMES[attribute] || attribute;
    const value = (rawValue === null || rawValue === true) && BOOLEAN_ATTRIBUTES.has(attribute)
      ? true
      : rawValue === null || rawValue === true
        ? ''
        : rawValue;
    if (attribute === 'style') {
      props.style = parseStyle(String(value));
    } else if (attribute === 'checked') {
      props.defaultChecked = value;
    } else if (attribute === 'selected') {
      props.defaultSelected = value;
    } else if (attribute === 'value' && ['input', 'textarea'].includes(node.tag)) {
      props.defaultValue = value;
    } else {
      props[name] = value;
    }
  }
  return props;
}

function renderNode(node, key, initialSeoRoute) {
  if (typeof node === 'string') return node;
  if (node.tag === 'section' && node.attrs?.id === 'work') {
    return createElement(HomeProjects, { key });
  }

  const tag = ELEMENT_NAMES[node.tag] || node.tag;
  const props = createProps(node, key);
  if (node.tag === 'main' && node.attrs?.id === 'app' && initialSeoRoute) {
    return createElement(tag, props, createElement(InitialSeoPage, { route: initialSeoRoute }));
  }
  if (VOID_ELEMENTS.has(node.tag) || !node.children?.length) {
    return createElement(tag, props);
  }

  const children = node.children.map((child, index) => renderNode(child, `${key}.${index}`, initialSeoRoute));
  return createElement(tag, props, ...children);
}

export default function SiteMarkup({ nodes, initialSeoRoute }) {
  return nodes.map((node, index) => renderNode(node, String(index), initialSeoRoute));
}

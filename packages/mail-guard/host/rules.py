"""Pure pre-send checks. Quoted history is excluded from all checks."""

from html.parser import HTMLParser
import re
import unicodedata


def fold(text):
    return ''.join(c for c in unicodedata.normalize('NFD', text.casefold())
                   if not unicodedata.combining(c))


class BodyParser(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.stack = []
        self.parts = []
        self.signatures = 0

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        classes = attrs.get('class', '').split()
        skip = (any(self.stack) or tag in ('blockquote', 'script', 'style')
                or 'gmail_quote' in classes)
        if not skip and 'gmail_signature' in classes:
            self.signatures += 1
        if tag in ('br', 'div', 'p', 'li', 'tr') and not skip:
            self.parts.append('\n')
        if tag not in ('br', 'img', 'hr', 'input', 'meta', 'link', 'wbr'):
            self.stack.append(skip)

    def handle_endtag(self, tag):
        if tag not in ('br', 'img', 'hr', 'input', 'meta', 'link', 'wbr') and self.stack:
            skip = self.stack.pop()
            if not skip and tag in ('div', 'p', 'li', 'tr'):
                self.parts.append('\n')

    def handle_data(self, data):
        if not any(self.stack):
            self.parts.append(data)


def normalize_draft(draft):
    text = draft.get('text', '')
    if draft.get('html'):
        parser = BodyParser()
        parser.feed(draft['html'])
        text = ''.join(parser.parts)
    text = '\n'.join(line for line in text.splitlines() if not line.lstrip().startswith('>')).strip()
    return dict(draft, text=text)


def flag(rule, message, excerpt):
    return [dict(rule=rule, message=message, excerpt=excerpt[:120])]


def subject_in_body(draft, params):
    line = next((s.strip() for s in draft['text'].splitlines() if s.strip()), '')
    if re.match(r'^(subject|asunto)\s*:', fold(line)) or (
            line and draft.get('subject') and fold(line) == fold(draft['subject'].strip())):
        return flag('subject-in-body', 'The subject appears at the start of the body.', line)
    return []


def ai_preamble(draft, params):
    lines = [s.strip() for s in draft['text'].splitlines() if s.strip()]
    for line in lines[:2] + lines[-2:]:
        if any(fold(phrase) in fold(line) for phrase in params['phrases']):
            return flag('ai-preamble', 'An AI drafting phrase may have been left in the email.', line)
    return []


def unrendered_markdown(draft, params):
    match = re.search(r'\*\*[^\n*]+\*\*|__[^\n_]+__|^#{1,6}\s+.+|```|\[[^\]\n]+\]\(https?://[^)]+\)',
                      draft['text'], re.MULTILINE)
    return flag('unrendered-markdown', 'Markdown appears as plain text.', match[0]) if match else []


def placeholder(draft, params):
    match = re.search(r'\[[A-Z][\w -]*\]|\{\{[^}]+\}\}|<insert\b[^>]*>|\b(?:TODO|TBD|XXX)\b', draft['text'])
    if match:
        return flag('placeholder', 'A placeholder still needs replacing.', match[0])
    for phrase in params['phrases']:
        if fold(phrase) in fold(draft['text']):
            return flag('placeholder', 'A configured placeholder still needs replacing.', phrase)
    return []


def greeting_mismatch(draft, params):
    recipients = draft.get('to', []) + draft.get('cc', [])
    match = re.match(r'\s*(?:hi|hello|dear|hola|buenos dias)\s+([^,\n!]+)[,!]', fold(draft['text']))
    if not match or not recipients:
        return []
    greeting = match[1].strip()
    if greeting in ('all', 'team', 'everyone'):
        return []
    for recipient in recipients:
        name = fold(recipient.get('name', '')).strip()
        local = fold(recipient.get('email', '').split('@')[0])
        names = {name, local, *(name.split()[:1]), *re.split(r'[._+-]', local)}
        if greeting in names:
            return []
    return flag('greeting-mismatch', 'The greeting names someone outside To/Cc.', draft['text'].splitlines()[0])


def missing_attachment(draft, params):
    if not draft.get('attachments'):
        for phrase in params['phrases']:
            match = re.search(r'\b' + re.escape(fold(phrase)) + r'\b', fold(draft['text']))
            if match:
                return flag('missing-attachment', 'The email mentions an attachment but none was found.',
                            draft['text'][match.start():match.end()])
    return []


def duplicate_signature(draft, params):
    parser = BodyParser()
    parser.feed(draft.get('html', ''))
    signatures = re.findall(r'^(?:thanks|thank you|regards|best(?: regards)?|cheers|sincerely|saludos|gracias)[,!]?\s*\n([^\n]+)',
                            fold(draft['text']), re.MULTILINE)
    if parser.signatures > 1 or len(signatures) != len(set(signatures)):
        return flag('duplicate-signature', 'A signature appears more than once.', draft['text'][-120:])
    return []


RULES = {
    'subject-in-body': (subject_in_body, {}),
    'ai-preamble': (ai_preamble, {'phrases': ["Here's a draft", 'Sure!', 'Certainly',
                     "Let me know if you'd like any changes", 'I hope this helps']}),
    'unrendered-markdown': (unrendered_markdown, {}),
    'placeholder': (placeholder, {'phrases': []}),
    'greeting-mismatch': (greeting_mismatch, {}),
    'missing-attachment': (missing_attachment, {'phrases': ['attached', 'attachment', 'adjunto', 'enclosed']}),
    'duplicate-signature': (duplicate_signature, {}),
}


def review_rules(draft, config=None):
    draft = normalize_draft(draft)
    flags = []
    for rule_id, (check, defaults) in RULES.items():
        overrides = (config or {}).get(rule_id, {})
        if overrides.get('enabled', True) is False:
            continue
        params = dict(defaults, **overrides)
        if 'phrases' in defaults:
            params['phrases'] = defaults['phrases'] + overrides.get('phrases', [])
        flags.extend(check(draft, params))
    return flags

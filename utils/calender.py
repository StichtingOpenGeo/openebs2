from calendar import HTMLCalendar
from itertools import groupby
from datetime import date

from django.utils.dates import MONTHS, WEEKDAYS_ABBR


class CountCalendar(HTMLCalendar):
    """
    Month calendar with a count per day.

    Month and day names come from Django's translations rather than
    LocaleHTMLCalendar, which calls locale.setlocale(): that fails on servers
    without the locale installed and changes the locale for the whole process.
    """

    def __init__(self, items):
        super(CountCalendar, self).__init__(firstweekday=0)
        self.counts = self.group_by_day(items)

    def formatweekday(self, day):
        return '<th class="%s">%s</th>' % (self.cssclasses_weekday_head[day], WEEKDAYS_ABBR[day])

    def formatmonthname(self, theyear, themonth, withyear=True):
        name = str(MONTHS[themonth])
        if withyear:
            name = '%s %s' % (name, theyear)
        return '<tr><th colspan="7" class="%s">%s</th></tr>' % (self.cssclass_month_head, name)

    def formatday(self, day, weekday):
        if day != 0:
            cssclass = self.cssclasses[weekday]
            day_date = date(self.year, self.month, day)
            if date.today() == day_date:
                cssclass += ' today'
            if day_date in self.counts:
                cssclass += ' filled'
                body = ['<ul>']
                for item in self.counts[day_date]:
                    body.append('<li>')
                    body.append(str(item['dcount']))
                    body.append('</li>')
                body.append('</ul>')
                return self.day_cell(cssclass, '<span class="day">%d</span> %s' % (day, ''.join(body)))
            return self.day_cell(cssclass, '<span class="day">%d</span>' % day)
        return self.day_cell('noday', '&nbsp;')

    def formatmonth(self, year, month, **kwargs):
        self.year, self.month = year, month
        return super(CountCalendar, self).formatmonth(year, month)

    def group_by_day(self, items):
        field = lambda item: item['date']
        return dict(
            [(day, list(items)) for day, items in groupby(items, field)]
        )

    def day_cell(self, cssclass, body):
        return '<td class="%s">%s</td>' % (cssclass, body)

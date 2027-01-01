# @summary Deletes the files in puppet::reportdir older than puppet::reportdays days, every day.
#
# Adds a daily root cron job that does it.
# Needs the Hiera keys puppet::reportdir and puppet::reportdays.
#
# Module dependencies: none.
class infra_populi::puppet_reports_cleanup {

  $reportdir  = lookup('puppet::reportdir')
  $reportdays = lookup('puppet::reportdays')

  cron { 'puppet_report_cleanup':
  command  => "find ${reportdir} -type f -mtime +${reportdays} | xargs rm",
  user     => root,
  monthday => '*',
  hour     => '0',
  minute   => '0',
  }

}

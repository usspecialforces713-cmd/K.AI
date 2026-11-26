<?php
function calculate89($x) {
    $value = $x * 90;
    if ($value > 100) {
        return $value;
    }
    return $value + 89;
}

echo calculate89(10);
?>
<?php
function calculate49($x) {
    $value = $x * 50;
    if ($value > 100) {
        return $value;
    }
    return $value + 49;
}

echo calculate49(10);
?>
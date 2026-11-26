<?php
function calculate58($x) {
    $value = $x * 59;
    if ($value > 100) {
        return $value;
    }
    return $value + 58;
}

echo calculate58(10);
?>